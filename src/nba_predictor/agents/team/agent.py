"""A team that predicts an NBA game: three specialists and a judge."""

from typing import Literal

from google.adk import Agent, Workflow
from google.adk.workflow import JoinNode
from google.genai import types
from pydantic import BaseModel, Field

from nba_predictor.agents.predictor.agent import MODEL, Prediction
from nba_predictor.games import recent_games, rest_days, season_record
from nba_predictor.injuries import missing_players
from nba_predictor.utils.config import config as app_config


class Report(BaseModel):
    """What one specialist found."""

    home_team: str = Field(description="The home team, spelled as in the tool's answer.")
    away_team: str = Field(description="The away team, spelled as in the tool's answer.")
    findings: list[str] = Field(description="Two to four facts that matter most, each with numbers from the tools.")
    helps: Literal["home", "away", "neither"] = Field(description="The team this evidence helps.")
    size: Literal["none", "small", "medium", "large"] = Field(description="How much it helps that team.")


SPECIALIST_RULES = """You study one part of an NBA game: {topic}. In the message, the first
team plays at home and the second plays away. Other agents study the rest,
so stay on your part and don't predict the result.

Look up both teams with your tools. Never use anything you remember, because
it is out of date. If a name isn't clear, pick the right one from the tool's
list and try again.

{advice}

Then say which team your evidence helps, and how much. If it helps neither,
the size is none.
"""

FORM_ADVICE = """Compare the home team's record at home with the away team's record away.
The average margin says more about how good a team is than its wins do. The
last ten games show whether something has changed."""

INJURY_ADVICE = """A player matters if they score a lot and have played most of the team's
games. If they have missed most of the season, the record already shows how
the team does without them. "Out" means they won't play. "Day-To-Day" means
they might, so count it less. Read the note too, because it can be about an
earlier game. Compare what both teams are missing, not just one."""

REST_ADVICE = """A team with 0 days off is playing two nights in a row, which hurts a
little. Many games in the last 7 days hurts a little too. Rest is never more
than a medium effect. If a team's next_game isn't the game you were asked
about, say so, and use none as the size."""

JUDGE_RULES = """You decide how likely the home team is to win an NBA game. You get reports
from three specialists, on form, injuries and rest. Each one saw only its
own part, so none of them knows the whole story.

1. Start with form, because it covers the whole season.
2. Then adjust for injuries. The form report doesn't know who is missing
   in this game.
3. Then adjust for rest, which usually matters least.
4. Check each size against the findings. If the numbers don't support it,
   trust the numbers.
5. Give the chance that the home team wins. The away team gets the rest,
   because NBA games can't end in a draw.

This season, the home team has won about 51 percent of games. Start from
that number, and move away from it only as far as the evidence allows. A
chance above 85 or below 15 percent should be rare.
"""

SETTINGS = types.GenerateContentConfig(temperature=app_config["llm"]["temperature"])

form_agent = Agent(
    name = "form_agent",
    model = MODEL,
    description = "Studies how well both teams play.",
    instruction = SPECIALIST_RULES.format(topic = "how well both teams play", advice = FORM_ADVICE),
    tools = [season_record, recent_games],
    output_schema = Report,
    generate_content_config = SETTINGS,
)

injury_agent = Agent(
    name = "injury_agent",
    model = MODEL,
    description = "Studies who is missing.",
    instruction = SPECIALIST_RULES.format(topic = "who is missing", advice = INJURY_ADVICE),
    tools = [missing_players],
    output_schema = Report,
    generate_content_config = SETTINGS,
)

rest_agent = Agent(
    name = "rest_agent",
    model = MODEL,
    description = "Studies how rested both teams are.",
    instruction = SPECIALIST_RULES.format(topic = "how rested both teams are", advice = REST_ADVICE),
    tools = [rest_days],
    output_schema = Report,
    generate_content_config = SETTINGS
)

judge = Agent(
    name = "judge",
    model = MODEL,
    description = "Weighs the reports and predicts the result.",
    instruction = JUDGE_RULES,
    output_schema = Prediction,
    generate_content_config = SETTINGS,
)

join_reports = JoinNode(name = "join_reports")

root_agent = Workflow(
    name = "team",
    edges = [
        ("START", form_agent, join_reports),
        ("START", injury_agent, join_reports),
        ("START", rest_agent, join_reports),
        (join_reports, judge)
    ],
)
