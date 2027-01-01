"""Tests for how the agents are set up. The model is never called."""

import pytest
from pydantic import ValidationError

from nba_predictor.agents.predictor.agent import Prediction, root_agent


def test_the_predictor_has_every_tool_and_no_randomness():
    names = {tool.__name__ for tool in root_agent.tools}
    assert names == {"season_record", "recent_games", "missing_players", "rest_days"}
    assert all(tool.__doc__ for tool in root_agent.tools)
    assert all(name in root_agent.instruction for name in names)
    assert root_agent.output_schema is Prediction
    assert root_agent.generate_content_config.temperature == 0


@pytest.mark.parametrize("chance", [-1, 101])
def test_a_chance_is_between_0_and_100(chance):
    with pytest.raises(ValidationError):
        Prediction(home_team="A", away_team="B", reason="-", home_win=chance)
