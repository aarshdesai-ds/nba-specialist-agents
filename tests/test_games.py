"""Tests for the season's NBA games. Nothing is downloaded."""

from datetime import datetime

import httpx
import pytest

from nba_predictor import games


def event(date, home, away, status="STATUS_FINAL", slug="regular-season"):
    """One game, the way ESPN sends it. The away team comes first here."""
    sides = [
        {"homeAway": "away", "score": str(away[1]), "team": {"displayName": away[0]}},
        {"homeAway": "home", "score": str(home[1]), "team": {"displayName": home[0]}},
    ]
    return {
        "date": date,
        "season": {"slug": slug},
        "status": {"type": {"name": status}},
        "competitions": [{"competitors": sides}],
    }


@pytest.fixture
def espn(monkeypatch):
    """A fake ESPN. Fill in its pages by month. Today is November 15, 2026."""
    pages = {"status": 200, "asked": []}

    class Clock(datetime):
        @classmethod
        def now(cls, tz=None):
            return datetime(2026, 11, 15, 12, 0, tzinfo=tz)

    def get(url, params=None, **kwargs):
        pages["asked"].append(params["dates"])
        return httpx.Response(
            pages["status"],
            json={"events": pages.get(params["dates"], [])},
            request=httpx.Request("GET", url),
        )

    monkeypatch.setattr(games, "datetime", Clock)
    monkeypatch.setattr(games.httpx, "get", get)
    games.load_games.cache_clear()
    yield pages
    games.load_games.cache_clear()


def test_only_finished_regular_season_games_are_kept(espn):
    lakers, celtics = ("Los Angeles Lakers", 110), ("Boston Celtics", 102)
    espn["202610"] = [
        event("2026-10-05T23:00Z", lakers, celtics, slug="preseason"),
        event("2026-10-22T02:00Z", lakers, celtics),
    ]
    espn["202611"] = [
        event("2026-11-10T00:30Z", celtics, lakers),
        event("2026-11-16T00:30Z", ("Boston Celtics", 0), ("Miami Heat", 0), status="STATUS_SCHEDULED"),
    ]
    found = games.load_games()
    assert espn["asked"] == ["202610", "202611"]
    assert [game["date"] for game in found] == ["2026-10-21", "2026-11-09"]
    assert found[0] == {
        "date": "2026-10-21",
        "home": "Los Angeles Lakers",
        "away": "Boston Celtics",
        "home_points": 110,
        "away_points": 102,
    }


def test_a_broken_website_raises_an_error(espn):
    espn["status"] = 503
    with pytest.raises(httpx.HTTPError):
        games.load_games()
