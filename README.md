# NBA Specialist Agents: Three Specialists Report, a Judge Predicts

A multi-agent system that predicts NBA games with **specialists**. One agent studies form, one studies injuries and one studies rest. None of them sees the others' work, and a judge combines their reports into the home team's chance of winning. A **single agent with all the same tools** predicts the same games, and both are scored against the real results. Every prediction is saved **before tip-off**. Built with Google ADK, Gemini and Pydantic, on live data.

*This is an independent learning project. It is not betting advice, and it is not affiliated with the NBA, its teams or ESPN.*

---

## At a Glance

| | Single agent | Specialist team |
|---|---|---|
| Model calls per game | 1 agent | 4 agents: form, injuries, rest and judge |
| Predictions saved before tip-off | 6 | 6 |
| Tokens for 6 games | **37,809** | **73,344** (1.9 times as many) |
| Average time per game | **13.6 s** | **25.5 s** |
| Same favorite as the other version | 6 of 6 games | 6 of 6 games |
| Score against real results | *waiting for the January 1, 2027 games* | *waiting for the January 1, 2027 games* |

There are **no accuracy results yet**. The table shows what the team costs. Whether it predicts any better is the question the scores will answer. See [What This Evaluation Does Not Show](#what-this-evaluation-does-not-show).

---

## Table of Contents

- [At a Glance](#at-a-glance)
- [Overview](#overview)
- [Design Questions](#design-questions)
- [Data](#data)
- [How It Works](#how-it-works)
- [Key Design Decisions and Findings](#key-design-decisions-and-findings)
- [Project Structure](#project-structure)
- [Requirements](#requirements)
- [How to Run](#how-to-run)
- [Evaluation](#evaluation)
- [Testing](#testing)
- [Known Limitations](#known-limitations)
- [Ideas for Extension](#ideas-for-extension)
- [Related Projects](#related-projects)
- [Data Source](#data-source)

---

## Overview

A team's record doesn't show who is missing tonight. On January 1, 2027, the San Antonio Spurs were 30–7. They were also playing for the second night in a row, without four players who together averaged almost 50 points a game. To predict that game, someone has to weigh a strong record against a bad night.

This project tries two ways to do it: one agent that looks at everything, and a team in which each agent looks at one thing.

For each game, the system:

1. **Looks up both teams** in live data. The agents are told never to use results, players or injuries they remember.
2. **Predicts twice**: once with the single agent, and once with the specialist team.
3. **Saves both predictions** with the time, the token count and how long they took.
4. **Scores them** once the game is over, and compares them with a simple guess.

---

## Design Questions

- Does splitting the evidence between specialists predict better than one agent that sees it all?
- Do specialists notice things that a single agent leaves out?
- Can a judge weigh three reports without overrating the small ones?
- How do you tell a missing star from a missing bench player?
- When an agent states a fact that no tool gave it, how do you find out?

---

## Data

All data comes from ESPN's public web API and is downloaded when it is needed. Nothing is stored in this repository except the predictions.

| Data | Used for |
|---|---|
| Scoreboard, one month at a time | Every result this season, and the games still to come |
| Injuries | Who is out or doubtful, with a short note |
| Player averages | Games played, minutes and points for 507 players |

The first night was predicted with **506 games** played, from October 20 to December 31, 2026. The home team won **259 of them (51.2%)**, so the simple guess used for scoring is 51%.

ESPN's injury list doesn't say how good a player is. The tool joins it with the player averages, so an agent can see that one missing player averages 28 points and another averages none.

---

## How It Works

### The specialist team

```
                       ┌── form_agent ─────┐
                       │                   │
 "Wizards vs Spurs" ───┼── injury_agent ───┼──► join_reports ──► judge ──► home win %
                       │                   │                  (no tools)
                       └── rest_agent ─────┘
```

The specialists run **at the same time** in an ADK `Workflow`, and a `JoinNode` waits for all three before the judge starts.

| Agent | Tools | Returns |
|---|---|---|
| `form_agent` | `season_record`, `recent_games` | `Report` |
| `injury_agent` | `missing_players` | `Report` |
| `rest_agent` | `rest_days` | `Report` |
| `judge` | none | `Prediction`: a reason and the home team's chance |
| `predictor` (the single agent) | all four | `Prediction` |

A `Report` holds two to four findings with numbers, **which team they help** (home, away or neither) and **how much** (none, small, medium or large).

All of them use `gemini-3.8-flash` at temperature 0.

### The tools

| Tool | What it returns |
|---|---|
| `season_record(team)` | Wins, losses and average margin, for home and away games separately |
| `recent_games(team)` | The last ten games from the team's side |
| `missing_players(team)` | Injured and resting players, top scorers first, with their status, note and averages |
| `rest_days(team)` | The next game, the full days off before it, and the games in the last 7 days |

Part of a name is enough, such as "Lakers". If it fits no team or more than one, the tool returns an error with the names to choose from. "Nets" fits two, because it is also part of "Hor**nets**".

### Predicting and scoring

- `predict.py` asks both versions about the next game day, four at a time. A saved prediction is never made again, and a failed one is not saved, so running it twice fills in only what is missing.
- `score.py` leaves out any prediction that was saved after tip-off.

---

## Key Design Decisions and Findings

**One number, not two.** NBA games can't end in a draw, so the agents give only the home team's chance. The away team gets the rest, and the chances can't fail to add up.

**How many games a player has missed matters.** If a star has missed most of the season, the team's record already shows how it does without them. The tool returns each player's games next to the team's, so the agents can tell new absences from old ones.

**The specialists noticed a player the single agent left out.** For Raptors vs Clippers, the single agent didn't mention that Toronto's top scorer, Scottie Barnes (28.1 points), was out. The team did, and gave Toronto 68% instead of 74%. This is one example, not a measured difference.

**A gap in the tools became a false statement.** The single agent called Kyshawn George the Wizards' "top scorer". He averages 17.6 points, and Anthony Davis averages 24.2. The tool lists only *missing* players, so the agent took the first name on that list for the best on the team. Every number it gave was right, which is why it was missed at first.

**"Ten in a row" meant "at least ten".** The agents reported ten-game streaks for the Bucks and the Celtics. The real streaks were 12 losses and 14 wins, but the tool shows only ten games. It has been left as it is, so that the agents see the same thing for the whole test.

**Temperature 0 is not perfectly repeatable.** The same game was asked about twice on the same day. The single agent went from 35% to 37%, and the team from 43% to 40%. Injury news may have changed in between.

---

## Project Structure

```
nba-specialist-agents/
│
├── README.md
├── .github/workflows/ci.yml     # GitHub runs ruff and the offline tests on every push
├── pyproject.toml               # Package settings: name, dependencies, pytest and ruff config
├── config.yaml                  # Model, temperature, predictions at once, ESPN timeout and cache time
├── .env                         # Not committed: the Gemini API key
│
├── src/nba_predictor/           # The installable package: import nba_predictor
│   ├── games.py                 # Downloads the season; record, recent games and rest tools
│   ├── injuries.py              # Player averages and the injury tool
│   ├── predict.py               # Asks both versions, saves their predictions
│   ├── score.py                 # Brier scores against the real results
│   ├── utils/config.py          # Reads config.yaml
│   └── agents/
│       ├── predictor/           # The single agent
│       └── team/                # Three specialists and the judge
│
├── data/predictions.jsonl       # Every saved prediction
│
└── tests/                       # 32 offline tests in 7 files
```

| Part | Lines (rounded) |
|---|---|
| Application | 670 |
| Tests | 500 |

---

## Requirements

Python 3.11 or newer (developed on 3.13) and a Gemini API key. The packages are listed in `pyproject.toml`:

```
google-adk
httpx
cachetools
python-dotenv
tzdata          (Windows only)
```

The tests also need `pytest`.

---

## How to Run

1. Clone the repository and create a virtual environment:
   ```powershell
   git clone https://github.com/aarshdesai-ds/nba-specialist-agents.git
   cd nba-specialist-agents
   python -m venv venv
   venv\Scripts\activate
   ```

2. Install the project, plus `pytest` and `ruff`:
   ```powershell
   python -m pip install -e ".[dev]"
   ```

3. Create a `.env` file in the project folder:
   ```
   GOOGLE_API_KEY=your-key-here
   ```

4. Ask about one game. The home team comes first:
   ```powershell
   adk run src/nba_predictor/agents/predictor
   adk run src/nba_predictor/agents/team
   ```

5. Predict the next game day, before it starts:
   ```powershell
   python -m nba_predictor.predict
   ```

6. Score it the next morning:
   ```powershell
   python -m nba_predictor.score
   ```

Steps 4 and 5 call the real model.

---

## Evaluation

Each prediction gets a **Brier score**: the squared distance between the home team's chance and what happened. **0 is perfect and 1 is the worst.** Each one is compared with a simple guess that gives every home team 51%. That guess scores about **0.25** a game, so a version has to stay below that to be worth anything.

### Predictions for January 1, 2027

The home team's chance of winning:

| Home | Away | Single agent | Specialist team |
|---|---|---|---|
| Washington Wizards | San Antonio Spurs | 37% | 40% |
| Detroit Pistons | Orlando Magic | 62% | 58% |
| Toronto Raptors | LA Clippers | 74% | 68% |
| Milwaukee Bucks | Philadelphia 76ers | 22% | 25% |
| Houston Rockets | Dallas Mavericks | 73% | 71% |
| Utah Jazz | Boston Celtics | 28% | 28% |

The team was closer to 50–50 in five of the six games, and the same in the other.

### What This Evaluation Does Not Show

- **There are no results yet.** Nothing here says that either version predicts well.
- **Six games are far too few.** After one night, the scores are mostly luck. It will take weeks of games to tell the versions apart.
- **The simple guess is a low bar.** Betting odds are a much harder one, and they are not compared here.
- **Each game was predicted once**, and answers can change a little between runs.
- **The agents' reasons are checked by hand**, and they contain mistakes. One said that the Pistons had won six of their last ten games, when it was five. There is no automatic check yet.

---

## Testing

**32 tests pass in about two seconds**, with no downloads, no real model calls and no API key.

| Area | Tests |
|---|---|
| Games, form and rest tools | 9 |
| Scoring | 8 |
| Injuries and averages | 3 |
| Predicting a night | 3 |
| Single agent | 3 |
| Specialist team, with a fake model | 2 |
| Settings read from `config.yaml` | 4 |

```powershell
python -m pytest -m "not llm"
```

`-m "not llm"` skips any test marked `llm`, which would call Gemini. None are marked yet, so today it runs all 32.

Before pushing, the same checks GitHub runs:

```powershell
ruff check .
ruff format --check .
```

**CI:** every push to `main` and every pull request runs these checks on GitHub (`.github/workflows/ci.yml`). `GOOGLE_API_KEY` comes from the repository secret, never from a file.

**The tests were tested too.** 22 bugs were planted one at a time in copies of the code, and the tests caught all 22. These rounds were run by hand and are not part of the repository.

---

## Known Limitations

- **ESPN's API is not documented.** It can change or stop working without notice.
- **No tool gives a team's top scorer**, which led to the false statement described above.
- **Streaks longer than ten games are cut short.**
- **Injury notes can be about an earlier game.** The agents are told to check, but they can get it wrong.
- **Upcoming games cover the current month only**, so on the last day of a month the next day's games are not found.
- **Regular season only.** The months are set in `MONTHS`, and the season in `AVERAGES_PARAMS`.
- **One model provider.**

---

## Ideas for Extension

### 1. Score many more games
Predict every game day until the difference between the versions is clearer than luck.

### 2. Compare with betting odds
Turn the odds into chances and score them the same way.

### 3. Check the reasons automatically
Compare each number and name in a reason with what the tools returned.

### 4. Measure each specialist
Leave one out at a time and see how much the score changes.

---

## Related Projects

- [Premier League Debate Agents](https://github.com/aarshdesai-ds/premier-league-debate-agents): the same test with a different kind of team. There, two agents **argue** for a side instead of studying one kind of evidence.
- [Live Sports MCP Server](https://github.com/aarshdesai-ds/live-sports-mcp-server): makes the tools from both projects available to any AI app.

---

## Data Source

Games, injuries and player averages: ESPN's public web API, which is undocumented and needs no key. This project is not affiliated with ESPN. See its website for its terms of use.
