"""One agent that predicts an NBA game by itself."""

from google.adk.agents import Agent
from google.genai import types
from pydantic import BaseModel, Field

from nba_predictor.games import recent_games, rest_days, season_record
from nba_predictor.injuries import missing_players
from nba_predictor.utils.config import config as app_config

MODEL = app_config["llm"]["model"]


class Prediction(BaseModel):
    """The chance that the home team wins."""

    home_team: str = Field(description="The home team, spelled as in the tool's answer.")
    away_team: str = Field(description="The away team, spelled as in the tool's answer.")
    reason: str = Field(description="Two or three sentences on what decided it.")
    home_win: int = Field(ge=0, le=100, description="Chance of a home win, in percent.")


PREDICT_RULES = """You predict NBA games. The first team in the message plays at home, and
the second plays away.

1. Look up both teams with all four tools: season_record, recent_games,
   missing_players and rest_days. Never use results, injuries or players you
   remember, because they are out of date. If a name isn't clear, pick the
   right one from the tool's list and try again.
2. Start with the season. Compare the home team's record at home with the
   away team's record away. The average margin says more about how good a
   team is than its wins do. The last ten games show whether something has
   changed.
3. Then look at who is missing. A player matters if they score a lot and
   have played most of the team's games. If they have missed most of the
   season, the record already shows how the team does without them. "Out"
   means they won't play. "Day-To-Day" means they might, so count it less.
   Read the note too, because it can be about an earlier game.
4. Then compare the rest. A team with 0 days off is playing two nights in a
   row, which hurts a little. Only use rest_days if its next_game is the
   game you were asked about.
5. Give the chance that the home team wins. The away team gets the rest,
   because NBA games can't end in a draw.

This season, the home team has won about 51 percent of games. Start from
that number, and move away from it only as far as the evidence allows. A
chance above 85 or below 15 percent should be rare.
"""

root_agent = Agent(
    name = "predictor",
    model = MODEL,
    description = "Predicts the result of an NBA game.",
    instruction = PREDICT_RULES,
    tools = [season_record, recent_games, missing_players, rest_days],
    output_schema = Prediction,
    generate_content_config = types.GenerateContentConfig(
        temperature = app_config["llm"]["temperature"]
    )
)
