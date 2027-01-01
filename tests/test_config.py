"""config.yaml holds the model settings, the ESPN timeout and the cache time; the code reads them from there."""

from nba_predictor import games, injuries, predict, score
from nba_predictor.agents.predictor.agent import MODEL
from nba_predictor.agents.predictor.agent import root_agent as predictor
from nba_predictor.agents.team.agent import form_agent, injury_agent, judge, rest_agent
from nba_predictor.utils.config import CONFIG_PATH, config, load_config

AGENTS = (predictor, form_agent, injury_agent, rest_agent, judge)


def test_config_file_is_at_the_project_root():
    assert CONFIG_PATH.name == "config.yaml"
    assert (CONFIG_PATH.parent / "pyproject.toml").exists()
    assert load_config() == config


def test_values_are_the_ones_the_code_used_before():
    assert config == {
        "llm": {"model": "gemini-3.8-flash", "temperature": 0},
        "predict": {"at_once": 4},
        "espn": {"timeout_seconds": 20, "cache_seconds": 600},
    }


def test_the_code_uses_the_config():
    assert MODEL == config["llm"]["model"]
    for agent in AGENTS:
        assert agent.model == config["llm"]["model"]
        assert agent.generate_content_config.temperature == config["llm"]["temperature"]
    assert predict.AT_ONCE == config["predict"]["at_once"]
    assert games.load_games.cache.ttl == config["espn"]["cache_seconds"]
    assert injuries.load_averages.cache.ttl == config["espn"]["cache_seconds"]


def test_numbers_the_instructions_say_in_words_stay_in_the_code():
    # The model reads "last ten games", "about 51 percent" and "the 7 days before".
    assert games.RECENT == 10
    assert "last ten games" in games.recent_games.__doc__
    assert score.GUESS == 51
    assert "the home team has won about 51 percent" in predictor.instruction.replace("\n", " ")
    assert "7 days" in games.rest_days.__doc__
