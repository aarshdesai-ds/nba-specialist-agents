"""Score the saved predictions against the real results."""

import json
from datetime import datetime

from nba_predictor.games import load_games
from nba_predictor.predict import PREDICTIONS_FILE

GUESS = 51


def brier_score(chance, home_won):
    """Measure how far a prediction was from the result.

    Args:
        chance: The home team's chance of winning, in percent.
        home_won: Whether the home team won.

    Returns:
        The Brier score: 0 is perfect and 1 is the worst.
    """
    return round((chance / 100 - home_won) ** 2, 3)


def score_round(path, games):
    """Score every saved prediction whose game is over.

    A prediction saved after tip-off is left out.

    Args:
        path: The saved predictions, from predict_round.
        games: The season's games, from load_games.

    Returns:
        A list of dicts with the version, both teams, the home team's
        chance, whether it won, the prediction's score, the score of a
        simple guess, and whether the favorite was right.
    """
    results = {
        (game["date"], game["home"], game["away"]): game["home_points"] > game["away_points"]
        for game in games
    }
    rows = []
    for line in path.read_text(encoding="utf-8").split("\n"):
        if line.strip():
            saved = json.loads(line)
            home_won = results.get((saved["date"], saved["home"], saved["away"]))
            if home_won is None:
                continue
            if datetime.fromisoformat(saved["saved_at"]) >= datetime.fromisoformat(saved["tipoff"]):
                continue
            chance = saved["prediction"]["home_win"]
            rows.append(
                {
                    "version": saved["version"],
                    "home": saved["home"],
                    "away": saved["away"],
                    "chance": chance,
                    "home_won": home_won,
                    "score": brier_score(chance, home_won),
                    "guess": brier_score(GUESS, home_won),
                    "right": (chance > 50) == home_won,
                }
            )
    return rows


def summarize(rows):
    """Average the scores of each version.

    Args:
        rows: The scored predictions, from score_round.

    Returns:
        A dict with, for each version, how many "games" were scored, how
        many favorites were "right", and the average "score" and "guess".
        A version without scored games is left out.
    """
    summary = {}
    for version in ("predictor", "team"):
        mine = [row for row in rows if row["version"] == version]
        if not mine:
            continue
        summary[version] = {
            "games": len(mine),
            "right": sum(row["right"] for row in mine),
            "score": round(sum(row["score"] for row in mine) / len(mine), 3),
            "guess": round(sum(row["guess"] for row in mine) / len(mine), 3),
        }
    return summary


if __name__ == "__main__":
    rows = score_round(PREDICTIONS_FILE, load_games())
    print(len(rows), "scored")
    for row in rows:
        print(
            " ",
            row["version"],
            row["home"],
            "vs",
            row["away"],
            row["chance"],
            row["home_won"],
            row["score"],
            row["right"],
        )
    for version, numbers in summarize(rows).items():
        print(" ", version, numbers)
