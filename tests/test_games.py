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


def played(day, home, away, home_points, away_points):
    return {
        "date": f"2026-11-{day:02}",
        "home": home,
        "away": away,
        "home_points": home_points,
        "away_points": away_points,
    }


NETS, HORNETS, LAKERS = "Brooklyn Nets", "Charlotte Hornets", "Los Angeles Lakers"
SEASON = [
    played(1, NETS, HORNETS, 100, 90),
    played(2, LAKERS, NETS, 120, 101),
    played(3, HORNETS, LAKERS, 99, 105),
]


def test_a_team_is_found_by_part_of_its_name(monkeypatch):
    monkeypatch.setattr(games, "load_games", lambda: SEASON)
    answer = games.all_games(" LAKERS ")
    assert answer["status"] == "success" and answer["team"] == LAKERS
    assert answer["games"] == [
        {
            "date": "2026-11-02",
            "opponent": NETS,
            "venue": "home",
            "points_for": 120,
            "points_against": 101,
            "result": "win",
        },
        {
            "date": "2026-11-03",
            "opponent": HORNETS,
            "venue": "away",
            "points_for": 105,
            "points_against": 99,
            "result": "win",
        },
    ]
    assert [game["result"] for game in games.all_games("brooklyn")["games"]] == ["win", "loss"]


@pytest.mark.parametrize("name, teams", [("nets", [NETS, HORNETS]), ("Bulls", [NETS, HORNETS, LAKERS])])
def test_an_unclear_name_gets_the_names_to_choose_from(monkeypatch, name, teams):
    monkeypatch.setattr(games, "load_games", lambda: SEASON)
    answer = games.all_games(name)
    assert answer["status"] == "error" and answer["teams"] == teams


def test_recent_games_are_the_last_ten(monkeypatch):
    season = [played(day, LAKERS, NETS, 100 + day, 100) for day in range(1, 13)]
    monkeypatch.setattr(games, "load_games", lambda: season)
    answer = games.recent_games("lakers")
    assert answer["status"] == "success" and answer["team"] == LAKERS
    assert [game["points_for"] for game in answer["games"]] == list(range(103, 113))
    assert games.recent_games("x")["status"] == "error"


def test_a_season_record_keeps_home_and_away_apart(monkeypatch):
    season = [*SEASON, played(4, LAKERS, HORNETS, 90, 100)]
    monkeypatch.setattr(games, "load_games", lambda: season)
    assert games.season_record("lakers") == {
        "status": "success",
        "team": LAKERS,
        "home": {"games": 2, "wins": 1, "losses": 1, "average_margin": 4.5},
        "away": {"games": 1, "wins": 1, "losses": 0, "average_margin": 6.0},
    }
    monkeypatch.setattr(games, "load_games", lambda: SEASON[:2])
    assert games.season_record("lakers")["away"] == {"games": 0}


def test_only_games_that_have_not_started_are_upcoming(espn):
    heat, bulls = ("Miami Heat", 0), ("Chicago Bulls", 0)
    espn["202611"] = [
        event("2026-11-14T00:30Z", heat, bulls),
        event("2026-11-15T17:00Z", heat, bulls, status="STATUS_SCHEDULED"),
        event("2026-11-15T20:00Z", heat, bulls, status="STATUS_POSTPONED"),
        event("2026-11-16T01:00Z", bulls, heat, status="STATUS_SCHEDULED"),
    ]
    assert games.upcoming_games() == [
        {
            "tipoff": "2026-11-15T20:00:00-05:00",
            "date": "2026-11-15",
            "home": "Chicago Bulls",
            "away": "Miami Heat",
        }
    ]
    assert espn["asked"] == ["202611"]


def test_rest_is_counted_up_to_the_next_game(monkeypatch):
    days = (1, 8, 12, 14)
    monkeypatch.setattr(games, "load_games", lambda: [played(day, LAKERS, NETS, 100, 90) for day in days])
    coming = [
        {"tipoff": "-", "date": "2026-11-15", "home": HORNETS, "away": "Miami Heat"},
        {"tipoff": "-", "date": "2026-11-15", "home": NETS, "away": LAKERS},
        {"tipoff": "-", "date": "2026-11-18", "home": LAKERS, "away": HORNETS},
    ]
    monkeypatch.setattr(games, "upcoming_games", lambda: coming)
    assert games.rest_days("lakers") == {
        "status": "success",
        "team": LAKERS,
        "next_game": coming[1],
        "days_off": 0,
        "games_in_last_7_days": 3,
    }
    monkeypatch.setattr(games, "upcoming_games", lambda: coming[2:])
    assert games.rest_days("lakers")["days_off"] == 3
    monkeypatch.setattr(games, "upcoming_games", list)
    assert games.rest_days("lakers")["status"] == "error"
