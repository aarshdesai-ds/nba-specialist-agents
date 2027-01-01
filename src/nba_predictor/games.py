"""The season's NBA games, from ESPN."""

from datetime import date, datetime, timedelta
from zoneinfo import ZoneInfo

import httpx
from cachetools.func import ttl_cache

from nba_predictor.utils.config import config as app_config

GAMES_URL = "https://site.api.espn.com/apis/site/v2/sports/basketball/nba/scoreboard"
MONTHS = ("202610", "202611", "202612", "202701", "202702", "202703", "202704")
US = ZoneInfo("America/New_York")
RECENT = 10


@ttl_cache(ttl=app_config["espn"]["cache_seconds"])
def load_games():
    """Get every NBA game played this season.

    Returns:
        A list of dicts, oldest first, with the date in New York, both
        teams and their points.

    Raises:
        httpx.HTTPError: If ESPN can't be reached.
    """
    games = []
    for month in MONTHS:
        if month > datetime.now(US).strftime("%Y%m"):
            break
        response = httpx.get(
            GAMES_URL, params={"dates": month, "limit": 500}, timeout=app_config["espn"]["timeout_seconds"]
        )
        response.raise_for_status()
        for event in response.json()["events"]:
            if (
                event["status"]["type"]["name"] != "STATUS_FINAL"
                or event["season"]["slug"] != "regular-season"
            ):
                continue
            sides = {side["homeAway"]: side for side in event["competitions"][0]["competitors"]}
            games.append(
                {
                    "date": datetime.fromisoformat(event["date"]).astimezone(US).strftime("%Y-%m-%d"),
                    "home": sides["home"]["team"]["displayName"],
                    "away": sides["away"]["team"]["displayName"],
                    "home_points": int(sides["home"]["score"]),
                    "away_points": int(sides["away"]["score"]),
                }
            )
    return games


def team_view(game, team):
    """Describe a game from one team's side.

    Args:
        game: A game from load_games.
        team: One of its two teams.

    Returns:
        A dict with the date, opponent, venue, points for and against,
        and the result: win or loss.
    """
    if game["home"] == team:
        venue = "home"
        other = "away"
    else:
        venue = "away"
        other = "home"
    points_for = game[f"{venue}_points"]
    points_against = game[f"{other}_points"]
    if points_for > points_against:
        result = "win"
    else:
        result = "loss"
    return {
        "date": game["date"],
        "opponent": game[other],
        "venue": venue,
        "points_for": points_for,
        "points_against": points_against,
        "result": result,
    }


def all_games(team):
    """Get every game a team has played this season, from its own side.

    Args:
        team: The team's name or part of it, as a person or a model wrote
            it.

    Returns:
        A dict with the team's full name and its games, oldest first. If
        the name doesn't match exactly one team, an error with the names
        to choose from.
    """
    games = load_games()
    names = sorted(set(game["home"] for game in games))
    team = team.strip().lower()
    matches = [name for name in names if team in name.lower()]
    if len(matches) != 1:
        return {
            "status": "error",
            "message": f"{team} doesn't match exactly one team. Use a name from the list.",
            "teams": matches or names,
        }
    name = matches[0]
    played = [team_view(game, name) for game in games if game["home"] == name or game["away"] == name]
    return {"status": "success", "team": name, "games": played}


def recent_games(team: str) -> dict:
    """Get an NBA team's last ten games.

    Args:
        team: The team's name, such as Boston Celtics or Lakers.

    Returns:
        The games, oldest first, with the points and result from the
        team's side. If the name isn't clear, an error with the names to
        choose from.
    """
    found = all_games(team)
    if found["status"] == "error":
        return found
    return {"status": "success", "team": found["team"], "games": found["games"][-RECENT:]}


def record(played):
    """Sum up a list of games.

    Args:
        played: Games from all_games.

    Returns:
        How many games there were, the wins and losses, and the average
        margin: points scored minus points allowed.
    """
    if not played:
        return {"games": 0}
    results = [game["result"] for game in played]
    return {
        "games": len(played),
        "wins": results.count("win"),
        "losses": results.count("loss"),
        "average_margin": round(
            sum(game["points_for"] - game["points_against"] for game in played) / len(played), 1
        ),
    }


def season_record(team: str) -> dict:
    """Get an NBA team's record this season, at home and away.

    Args:
        team: The team's name, such as Boston Celtics or Lakers.

    Returns:
        For home and away games separately: the wins, losses and average
        margin, which is points scored minus points allowed. If the name
        isn't clear, an error with the names to choose from.
    """
    found = all_games(team)
    if found["status"] == "error":
        return found
    home = [game for game in found["games"] if game["venue"] == "home"]
    away = [game for game in found["games"] if game["venue"] == "away"]
    return {"status": "success", "team": found["team"], "home": record(home), "away": record(away)}


def upcoming_games():
    """Get this month's NBA games that haven't started yet.

    Returns:
        A list of dicts, soonest first, with the tip-off time and date in
        New York, and both teams.

    Raises:
        httpx.HTTPError: If ESPN can't be reached.
    """
    now = datetime.now(US)
    response = httpx.get(
        GAMES_URL,
        params={"dates": now.strftime("%Y%m"), "limit": 500},
        timeout=app_config["espn"]["timeout_seconds"],
    )
    response.raise_for_status()
    games = []
    for event in response.json()["events"]:
        if event["status"]["type"]["name"] != "STATUS_SCHEDULED":
            continue
        tipoff = datetime.fromisoformat(event["date"]).astimezone(US)
        if tipoff <= now:
            continue
        sides = {side["homeAway"]: side for side in event["competitions"][0]["competitors"]}
        games.append(
            {
                "tipoff": tipoff.isoformat(),
                "date": tipoff.strftime("%Y-%m-%d"),
                "home": sides["home"]["team"]["displayName"],
                "away": sides["away"]["team"]["displayName"],
            }
        )
    return games


def rest_days(team: str) -> dict:
    """Get how rested an NBA team is for its next game.

    Args:
        team: The team's name, such as Boston Celtics or Lakers.

    Returns:
        The team's next game, its full days off before it, and how many
        games it played in the 7 days before. 0 days off means it plays
        two nights in a row. If the name isn't clear, an error with the
        names to choose from.
    """
    found = all_games(team)
    if found["status"] == "error":
        return found
    coming = [
        game for game in upcoming_games() if game["home"] == found["team"] or game["away"] == found["team"]
    ]
    if not coming:
        return {"status": "error", "message": f"{found['team']} has no more games this month."}
    next_date = date.fromisoformat(coming[0]["date"])
    dates = [date.fromisoformat(game["date"]) for game in found["games"]]
    days_off = (next_date - dates[-1]).days - 1
    week = [day for day in dates if day >= next_date - timedelta(days=7)]
    return {
        "status": "success",
        "team": found["team"],
        "next_game": coming[0],
        "days_off": days_off,
        "games_in_last_7_days": len(week),
    }


if __name__ == "__main__":
    for name in ("spurs", "wizards"):
        result = rest_days(name)
        print(result["team"], result["next_game"]["date"], result["days_off"], result["games_in_last_7_days"])
    print(rest_days("nets")["status"])
