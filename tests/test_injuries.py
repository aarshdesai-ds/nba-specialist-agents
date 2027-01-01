"""Tests for injuries and player averages. Nothing is downloaded."""

import httpx
import pytest

from nba_predictor import injuries


def athlete(name, games_played, minutes, points):
    return {
        "athlete": {"displayName": name},
        "categories": [
            {"name": "offensive", "values": [points, 99.0]},
            {"name": "general", "values": [games_played, minutes, 99.0]},
        ],
    }


def injury(name, status="Out", **more):
    return {"athlete": {"displayName": name}, "status": status, **more}


PAGES = {
    injuries.AVERAGES_URL: {
        "athletes": [athlete("Bench", 20.0, 8.04, 2.26), athlete("Star", 33.0, 35.96, 27.44)]
    },
    injuries.INJURIES_URL: {
        "injuries": [
            {"displayName": "Miami Heat", "injuries": [injury("Other")]},
            {
                "displayName": "Boston Celtics",
                "injuries": [
                    injury("Rookie"),
                    injury("Bench", shortComment="Sore knee."),
                    injury("Star", "Day-To-Day", shortComment="Resting."),
                ],
            },
        ]
    },
}


@pytest.fixture(autouse=True)
def espn(monkeypatch):
    def get(url, **kwargs):
        return httpx.Response(200, json=PAGES[url], request=httpx.Request("GET", url))

    def all_games(team):
        if team != "celtics":
            return {"status": "error", "message": "Unclear.", "teams": []}
        return {"status": "success", "team": "Boston Celtics", "games": [{}] * 34}

    monkeypatch.setattr(injuries.httpx, "get", get)
    monkeypatch.setattr(injuries, "all_games", all_games)
    injuries.load_averages.cache_clear()
    yield
    injuries.load_averages.cache_clear()


def test_averages_are_found_by_name():
    averages = injuries.load_averages()
    assert averages["Star"] == {"games_played": 33, "average_minutes": 36.0, "average_points": 27.4}


def test_a_teams_missing_players_come_with_the_top_scorers_first():
    answer = injuries.missing_players("celtics")
    assert (answer["status"], answer["team"], answer["team_games"]) == ("success", "Boston Celtics", 34)
    assert [player["name"] for player in answer["players"]] == ["Star", "Bench", "Rookie"]
    assert answer["players"][0] == {
        "name": "Star",
        "status": "Day-To-Day",
        "note": "Resting.",
        "games_played": 33,
        "average_minutes": 36.0,
        "average_points": 27.4,
    }
    assert answer["players"][2] == {"name": "Rookie", "status": "Out", "note": "", **injuries.NO_GAMES}


def test_an_unclear_team_is_an_error():
    assert injuries.missing_players("nets")["status"] == "error"
