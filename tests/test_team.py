"""Tests for the team of specialists. A fake model answers, so nothing is sent to Gemini."""

import asyncio
import json

from google.adk.models import BaseLlm, LlmResponse
from google.adk.runners import InMemoryRunner
from google.genai import types

from nba_predictor.agents.predictor.agent import Prediction
from nba_predictor.agents.team import agent as team
from nba_predictor.games import recent_games, rest_days, season_record
from nba_predictor.injuries import missing_players

PREDICTION = {"home_team": "Miami Heat", "away_team": "Chicago Bulls", "reason": "Form.", "home_win": 60}


class FakeModel(BaseLlm):
    """Gives one answer, and remembers what it was sent."""

    model: str = "fake"
    answer: dict
    seen: list

    async def generate_content_async(self, llm_request, stream=False):
        self.seen.append("".join(part.text or "" for c in llm_request.contents for part in c.parts))
        text = json.dumps(self.answer)
        yield LlmResponse(content=types.Content(role="model", parts=[types.Part(text=text)]))


def test_each_specialist_sees_only_its_own_evidence():
    parts = [
        (team.form_agent, [season_record, recent_games], team.FORM_ADVICE),
        (team.injury_agent, [missing_players], team.INJURY_ADVICE),
        (team.rest_agent, [rest_days], team.REST_ADVICE),
    ]
    for agent, tools, advice in parts:
        assert agent.tools == tools and agent.output_schema is team.Report
        assert advice in agent.instruction
        assert agent.generate_content_config.temperature == 0
    assert team.judge.tools == [] and team.judge.output_schema is Prediction
    assert team.judge.instruction == team.JUDGE_RULES


def test_the_judge_gets_all_three_reports_and_gives_the_answer(monkeypatch):
    def report(finding):
        return {
            "home_team": "Miami Heat",
            "away_team": "Chicago Bulls",
            "findings": [finding],
            "helps": "home",
            "size": "small",
        }

    answers = {
        "form_agent": report("Better margin."),
        "injury_agent": report("Star is out."),
        "rest_agent": report("Two days off."),
        "judge": PREDICTION,
    }
    models = {name: FakeModel(answer=answer, seen=[]) for name, answer in answers.items()}
    for node in team.root_agent.graph.nodes:
        if node.name in models:
            monkeypatch.setattr(node, "model", models[node.name])

    async def ask():
        runner = InMemoryRunner(agent=team.root_agent, app_name="tests")
        session = await runner.session_service.create_session(app_name="tests", user_id="tests")
        message = types.Content(role="user", parts=[types.Part(text="Heat vs Bulls")])
        final = []
        async for event in runner.run_async(user_id="tests", session_id=session.id, new_message=message):
            if event.is_final_response() and event.content and event.content.parts:
                final.append((event.author, event.content.parts[0].text))
        return final

    final = asyncio.run(ask())
    for name in ("form_agent", "injury_agent", "rest_agent"):
        assert models[name].seen == ["Heat vs Bulls"]
    [message] = models["judge"].seen
    assert all(finding in message for finding in ("Better margin.", "Star is out.", "Two days off."))
    assert final[-1][0] == "judge" and json.loads(final[-1][1]) == PREDICTION
