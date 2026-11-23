"""Pool size k: an opt-in Player setting for how many Candidates (b), (c) and (J) propose per batch."""

import pytest

from linxicon_agent.agent.loop import Agent, play_game
from linxicon_agent.env.environment import FakeEnvironment, Game
from linxicon_agent.runner import players
from linxicon_agent.trace.trace import TraceWriter, read_trace
from tests.test_agent import RecordedModel, candidate
from tests.test_value_agents import RecordedJev, calibration  # calibration is a pytest fixture

POOL = [f"word{chr(97 + i // 26)}{chr(97 + i % 26)}" for i in range(20)]


def play_j(tmp_path, calibration, outputs, **settings):
    model, jev = RecordedModel(*outputs), RecordedJev({("twenty", "wordat"): 0.95, ("writing", "wordat"): 0.95})
    env = FakeEnvironment("twenty", "writing", {("wordat", "twenty"): 0.6, ("wordat", "writing"): 0.6})
    path = tmp_path / "trace.jsonl"
    with model.client() as llm, jev.client() as client, \
            TraceWriter(path, player="J", game=Game("practice")) as trace:
        result = play_game(env, Game("practice"),
                           Agent(llm, generator="J", jev=client, calibration=calibration, **settings), trace)
    return result, model, jev, next(e for e in read_trace(path) if e["event"] == "turn")


def test_generator_j_with_k_20_asks_for_and_scores_20_candidates_and_traces_k(tmp_path, calibration):
    result, model, jev, turn = play_j(tmp_path, calibration, [{"candidates": [candidate(w) for w in POOL]}], k=20)

    assert result.status == "won"
    assert "Propose 20 Candidates." in model.requests[0]["messages"][1]["content"]
    schema = model.requests[0]["response_format"]["json_schema"]["schema"]["properties"]["candidates"]
    assert (schema["minItems"], schema["maxItems"]) == (20, 20)
    assert all(len(r["state"]["candidates"]) == 20 for r in jev.requests)
    assert turn["selected"] == "wordat" and len(turn["candidates"]) == 20
    assert turn["k"] == 20


def test_without_k_a_turn_has_no_k_field(tmp_path, calibration):
    *_, turn = play_j(tmp_path, calibration, [{"candidates": [candidate(w) for w in POOL[10:]]}])
    assert "k" not in turn


def test_a_batch_of_the_wrong_size_is_unusable_and_regenerates(tmp_path, calibration):
    *_, turn = play_j(tmp_path, calibration, [{"candidates": [candidate(w) for w in POOL[:10]]},
                                              {"candidates": [candidate(w) for w in POOL]}], k=20)
    assert turn["attempts"][0]["error"] == "Expected at least 20 Candidates"
    assert turn["selected"] == "wordat"


def test_an_overlong_batch_keeps_its_first_k_candidates(tmp_path, calibration):
    extra = [candidate(w) for w in ("spare", "extra", "more")]
    *_, turn = play_j(tmp_path, calibration, [{"candidates": [candidate(w) for w in POOL] + extra}], k=20)
    assert turn["attempts"][0]["error"] is None
    assert [c["word"] for c in turn["candidates"]] == POOL


def test_an_opt_in_k_raises_max_tokens_and_the_default_keeps_2048(tmp_path, calibration):
    _, model, *_ = play_j(tmp_path, calibration, [{"candidates": [candidate(w) for w in POOL * 4]}], k=80)
    assert model.requests[0]["max_tokens"] == 3200
    _, model, *_ = play_j(tmp_path, calibration, [{"candidates": [candidate(w) for w in POOL[10:]]}])
    assert model.requests[0]["max_tokens"] == 2048


@pytest.mark.parametrize("generator, k", [("a", 5), ("J", 1), ("J", 0)])
def test_the_agent_refuses_a_k_its_generator_cannot_use(calibration, generator, k):
    with pytest.raises(ValueError, match=r"\bk\b"):
        Agent(None, generator=generator, k=k)


@pytest.mark.parametrize("settings, message", [
    ({"generator": "a", "k": 20}, "k is for generators b, c and J"),
    ({"generator": "J", "k": 1}, "k must be an integer from 2 to 100, not 1"),
    ({"generator": "J", "k": 101}, "k must be an integer from 2 to 100, not 101"),
    ({"generator": "J", "k": 20.0}, "k must be an integer from 2 to 100, not 20.0"),
    ({"generator": "J", "k": True}, "k must be an integer from 2 to 100, not True"),
])
def test_player_settings_refuse_a_bad_k(settings, message):
    with pytest.raises(ValueError, match=message):
        players.check(settings)


def test_player_settings_accept_k():
    players.check({"generator": "J", "k": 40})
