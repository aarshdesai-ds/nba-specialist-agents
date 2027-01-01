"""Tests for scoring saved predictions. Nothing is downloaded."""

import json

import pytest

from nba_predictor import predict, score
from nba_predictor.games import load_games


def saved(version, chance, date="2027-01-05", home="Miami Heat", saved_at="12:00:00"):
    return {
        "version": version,
        "tipoff": f"{date}T19:00:00-05:00",
        "date": date,
        "home": home,
        "away": "Chicago Bulls",
        "saved_at": f"{date}T{saved_at}-05:00",
        "prediction": {"home_win": chance},
    }


def played(date, home_points, away_points):
    return {
        "date": date,
        "home": "Miami Heat",
        "away": "Chicago Bulls",
        "home_points": home_points,
        "away_points": away_points,
    }


def write(path, rows):
    path.write_text("".join(json.dumps(row) + "\n" for row in rows), encoding="utf-8")
    return path


def test_it_scores_the_nba_and_not_soccer():
    assert score.load_games is load_games
    assert score.PREDICTIONS_FILE == predict.PREDICTIONS_FILE


@pytest.mark.parametrize(
    "chance, home_won, expected", [(100, True, 0), (100, False, 1), (30, False, 0.09), (30, True, 0.49)]
)
def test_a_score_grows_with_the_mistake(chance, home_won, expected):
    assert score.brier_score(chance, home_won) == expected


def test_each_game_is_scored_by_its_own_date(tmp_path):
    rows = [saved("predictor", 70), saved("team", 40), saved("team", 40, date="2027-01-07")]
    path = write(tmp_path / "predictions.jsonl", rows)
    games = [played("2027-01-05", 110, 100), played("2027-01-07", 90, 100)]
    scored = score.score_round(path, games)
    assert [(row["home_won"], row["score"], row["right"]) for row in scored] == [
        (True, 0.09, True),
        (True, 0.36, False),
        (False, 0.16, True),
    ]
    assert [row["guess"] for row in scored] == [0.24, 0.24, 0.26]


def test_unplayed_games_and_late_predictions_are_left_out(tmp_path):
    rows = [saved("team", 60, home="Utah Jazz"), saved("team", 60, saved_at="19:00:00")]
    path = write(tmp_path / "predictions.jsonl", rows)
    assert score.score_round(path, [played("2027-01-05", 110, 100)]) == []


def test_each_version_is_averaged_alone():
    rows = [
        {"version": "predictor", "score": 0.1, "guess": 0.24, "right": True},
        {"version": "predictor", "score": 0.3, "guess": 0.26, "right": False},
    ]
    assert score.summarize(rows) == {"predictor": {"games": 2, "right": 1, "score": 0.2, "guess": 0.25}}
