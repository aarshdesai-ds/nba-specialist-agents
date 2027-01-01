"""Tests for predicting a night of games. The agents are never really asked."""

import asyncio
import json

from nba_predictor import predict


def game(date, home="Miami Heat", away="Chicago Bulls"):
    return {"tipoff": f"{date}T19:00:00-05:00", "date": date, "home": home, "away": away}


def fake_ask(asked, failing=()):
    async def ask(agent, message):
        await asyncio.sleep(0.01)
        asked.append((agent.name, message))
        failed = agent.name in failing
        return {
            "prediction": None if failed else {"home_win": 60},
            "error": "ServerError" if failed else None,
            "input_tokens": 10,
            "output_tokens": 5,
            "seconds": 0.1,
        }

    return ask


def rows(path):
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines()]


def test_both_versions_are_saved_once(tmp_path, monkeypatch):
    path, asked = tmp_path / "data" / "predictions.jsonl", []
    monkeypatch.setattr(predict, "ask", fake_ask(asked))
    asyncio.run(predict.predict_round([game("2027-01-05")], path))
    asyncio.run(predict.predict_round([game("2027-01-05")], path))
    assert sorted(asked) == [
        ("predictor", "Miami Heat vs Chicago Bulls"),
        ("team", "Miami Heat vs Chicago Bulls"),
    ]
    first = rows(path)[0]
    assert first["date"] == "2027-01-05" and first["home"] == "Miami Heat"
    assert first["prediction"] == {"home_win": 60} and first["saved_at"][-6:] in ("-05:00", "-04:00")


def test_the_same_teams_on_another_day_are_a_new_game(tmp_path, monkeypatch):
    path, asked = tmp_path / "predictions.jsonl", []
    monkeypatch.setattr(predict, "ask", fake_ask(asked))
    asyncio.run(predict.predict_round([game("2027-01-05")], path))
    asyncio.run(predict.predict_round([game("2027-01-07")], path))
    assert sorted(row["date"] for row in rows(path)) == ["2027-01-05"] * 2 + ["2027-01-07"] * 2


def test_a_failed_prediction_is_tried_again(tmp_path, monkeypatch, capsys):
    path, asked = tmp_path / "predictions.jsonl", []
    monkeypatch.setattr(predict, "ask", fake_ask(asked, failing=("team",)))
    asyncio.run(predict.predict_round([game("2027-01-05")], path))
    assert [row["version"] for row in rows(path)] == ["predictor"] and "FAILED" in capsys.readouterr().out
    monkeypatch.setattr(predict, "ask", fake_ask(asked))
    asyncio.run(predict.predict_round([game("2027-01-05")], path))
    assert sorted(row["version"] for row in rows(path)) == ["predictor", "team"]
