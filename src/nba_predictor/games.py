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

if __name__ == "__main__":
    games = load_games()
    print(len(games))
    print(games[0])