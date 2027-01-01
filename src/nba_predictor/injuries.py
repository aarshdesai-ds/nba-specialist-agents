"""Who is injured, from ESPN, and how much they usually play."""

import httpx
from cachetools.func import ttl_cache

from nba_predictor.games import all_games
from nba_predictor.utils.config import config as app_config

INJURIES_URL = "https://site.api.espn.com/apis/site/v2/sports/basketball/nba/injuries"
AVERAGES_URL = "https://site.web.api.espn.com/apis/common/v3/sports/basketball/nba/statistics/byathlete"
AVERAGES_PARAMS = {"season": 2027, "seasontype": 2, "isqualified": "false", "limit": 1000}
NO_GAMES = {"games_played": 0, "average_minutes": 0, "average_points": 0}


@ttl_cache(ttl=app_config["espn"]["cache_seconds"])
def load_averages():
    """Get every player's averages this season.

    Returns:
        A dict from each player's name to the games played, average
        minutes and average points.

    Raises:
        httpx.HTTPError: If ESPN can't be reached.
    """
    response = httpx.get(AVERAGES_URL, params=AVERAGES_PARAMS, timeout=app_config["espn"]["timeout_seconds"])
    response.raise_for_status()
    averages = {}
    for player in response.json()["athletes"]:
        values = {category["name"]: category["values"] for category in player["categories"]}
        averages[player["athlete"]["displayName"]] = {
            "games_played": int(values["general"][0]),
            "average_minutes": round(values["general"][1], 1),
            "average_points": round(values["offensive"][0], 1),
        }
    return averages


def missing_players(team: str) -> dict:
    """Get an NBA team's injured and resting players.

    Args:
        team: The team's name, such as Boston Celtics or Lakers.

    Returns:
        How many games the team has played, and its missing or doubtful
        players, top scorers first, with their status, a note, games
        played, and average minutes and points. If a player has missed
        most of the season, the team's record already shows it. If the
        name isn't clear, an error with the names to choose from.
    """
    found = all_games(team)
    if found["status"] == "error":
        return found
    response = httpx.get(INJURIES_URL, timeout=app_config["espn"]["timeout_seconds"])
    response.raise_for_status()
    players = []
    averages = load_averages()
    for group in response.json()["injuries"]:
        if group["displayName"] != found["team"]:
            continue
        for injury in group["injuries"]:
            name = injury["athlete"]["displayName"]
            players.append(
                {
                    "name": name,
                    "status": injury["status"],
                    "note": injury.get("shortComment", ""),
                    **averages.get(name, NO_GAMES),
                }
            )
    players.sort(key=lambda player: player["average_points"], reverse=True)
    return {"status": "success", "team": found["team"], "team_games": len(found["games"]), "players": players}


if __name__ == "__main__":
    result = missing_players("spurs")
    print(result["team"], result["team_games"])
    for player in result["players"]:
        print(player["name"], player["status"], player["average_points"], player["games_played"])
    print(missing_players("nets")["status"])
