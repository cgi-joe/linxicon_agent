"""pool-probe: one (J) turn per frozen Board, k and rep, on the trial ledger; then its summary."""

import csv
import json

import httpx
import pytest

from linxicon_agent.runner.pool_probe import main
from linxicon_agent.trace.trace import read_trace
from tests.test_run_trial import ScriptedJev, ScriptedModel

ROSTER = """
model = "anthropic/claude-haiku-5.5"
rate = 2.5

[spend]
cap_usd = 25.0
reserve_usd = 0.001
trial_cap_usd = {trial_cap}

[players.J-off]
generator = "J"
"""


@pytest.fixture(autouse=True)
def api_key(monkeypatch):
    monkeypatch.setenv("OPENROUTER_API_KEY", "test-key")


@pytest.fixture
def lab(tmp_path):
    """Two Practice-train (J) Games: sun/tea ran 6 Placements, fog/ice ran 2."""
    for n, (tl, br, words) in enumerate([("sun", "tea", ["ant", "dog", "elk", "yak", "owl", "cat"]),
                                         ("fog", "ice", ["mist", "snow"])], 1):
        lines = [{"event": "game_start", "player": "J", "tl": tl, "br": br, "budget": 48}]
        lines += [{"event": "placement", "n": i, "word": w, "outcome": "linked", "reason": None,
                   "scores": [[tl, 0.5]], "added": [[w, tl, 0.5]], "evicted": []} for i, w in enumerate(words, 1)]
        game = tmp_path / "runs" / "practice-train" / "J" / f"{n:03d}"
        game.mkdir(parents=True)
        (game / "trace.jsonl").write_text("".join(json.dumps(x) + "\n" for x in lines))
    (tmp_path / "roster.toml").write_text(ROSTER.format(trial_cap=10.0))
    return tmp_path


def probe(lab, *extra, **transports):
    return main(["--config", str(lab / "roster.toml"), "--runs", str(lab / "runs"), "--k", "10", "20",
                 "--reps", "2", "--openings", "2", "--mid", "1", *extra], **transports)


def test_dry_run_lists_openings_and_mid_game_boards_and_spends_nothing(lab, capsys):
    assert probe(lab, "--dry-run") == 0
    out = capsys.readouterr().out
    assert "3 states (2 openings), k = 10, 20, 2 reps: 12 turns" in out
    assert "001@0" in out and "002@0" in out and "001@3" in out  # 002 ran 2 Placements: no mid-Game Board
    assert not (lab / "runs" / "ledger.jsonl").exists()


def test_a_run_plays_one_turn_per_state_k_and_rep_on_the_trial_ledger_then_summarizes(lab, capsys):
    model, jev = ScriptedModel(["owl", "cow", "hen"]), ScriptedJev()
    assert probe(lab, openrouter_transport=httpx.MockTransport(model),
                 jev_transport=httpx.MockTransport(jev)) == 0
    run_dir = next((lab / "runs" / "trials" / "pool-probe").iterdir())
    manifest = json.loads((run_dir / "manifest.json").read_text())
    assert manifest["trial"] is True and manifest["ks"] == [10, 20] and manifest["states"] == ["001@0", "002@0", "001@3"]

    k20 = read_trace(run_dir / "k20.jsonl")
    assert [e["event"] for e in k20[:2]] == ["probe", "turn"]
    turns = [e for e in k20 if e["event"] == "turn"]
    assert len(turns) == 6 and all(t["k"] == 20 for t in turns)
    assert not any("k" in e for e in read_trace(run_dir / "k10.jsonl") if e["event"] == "turn")
    assert {len(r["state"]["candidates"]) for r in jev.requests} == {1}  # the padding is Board words, filtered

    ledger = [json.loads(x) for x in (lab / "runs" / "ledger.jsonl").read_text().splitlines()]
    assert ledger and all(x["trial"] for x in ledger)
    assert {x["player"] for x in ledger} == {"pool-probe-k10", "pool-probe-k20"}

    assert main(["--config", str(lab / "roster.toml"), "--runs", str(lab / "runs"), "--analyze", str(run_dir)]) == 0
    rows = list(csv.DictReader((run_dir / "summary-all.csv").open()))
    assert [r["k"] for r in rows] == ["10", "20"]
    assert all(r["states"] == "3" and r["modal_pick_share"] == "1.0" for r in rows)  # a scripted model never varies


def test_a_run_over_the_trial_cap_left_is_refused_before_any_call(lab, capsys):
    (lab / "roster.toml").write_text(ROSTER.format(trial_cap=0.0001))
    with pytest.raises(SystemExit):
        probe(lab)
    assert "over the $0.00 left under the trial cap" in capsys.readouterr().err
    assert not (lab / "runs" / "trials").exists()
