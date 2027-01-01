"""The season's NBA games, from ESPN."""

from datetime import datetime
from functools import lru_cache
from zoneinfo import ZoneInfo

import httpx

GAMES_URL = "https://site.api.espn.com/apis/site/v2/sports/basketball/nba/scoreboard"
MONTHS = ("202610", "202611", "202612", "202701", "202702", "202703", "202704")
US = ZoneInfo("America/New_York")

@lru_cache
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
        response = httpx.get(GAMES_URL, params = {"dates": month, "limit": 500}, timeout=20)
        response.raise_for_status()
        for event in response.json()['events']:
            if event["status"]["type"]["name"] != "STATUS_FINAL" or event["season"]["slug"] != "regular-season":
                continue
            sides = {side["homeAway"]: side for side in event["competitions"][0]["competitors"]}
            games.append({
                "date": datetime.fromisoformat(event["date"]).astimezone(US).strftime("%Y-%m-%d"),
                "home": sides["home"]["team"]["displayName"],
                "away": sides["away"]["team"]["displayName"],
                "home_points": int(sides["home"]["score"]),
                "away_points": int(sides["away"]["score"]),
            })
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
    if game['home'] == team:
        venue = 'home'
        other = 'away'
    else:
        venue = "away"
        other = 'home'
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
    names = sorted(set(game['home'] for game in games))
    team = team.strip().lower()
    matches = [name for name in names if team in name.lower()]
    if len(matches) != 1:
        return {"status": "error", "message": f"{team} doesn't match exactly one team. Use a name from the list.", "teams": matches or names}
    name = matches[0]
    played = [team_view(game, name) for game in games if game['home'] == name or game['away'] == name]
    return {"status": "success", "team": name, "games": played}

if __name__ == "__main__":
    found = all_games(" lakers ")
    print(found["team"], len(found["games"]))
    print(found["games"][-1])
    print(all_games("nets")["teams"])
    print(len(all_games("Los Angeles Clippers")["teams"]))