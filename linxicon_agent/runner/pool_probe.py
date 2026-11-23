"""pool-probe: how stable is (J)'s pick as the pool size k grows? A trial, on frozen Boards.

Each state is a Board from a Practice-train (J) Trace: an opening (Placement 0) or a mid-Game Board.
For every state, every k and every rep, a fresh KB-off (J) Agent plays one turn (`Agent.choose`,
regeneration included) and nothing is placed. Each k's turns go to `k<k>.jsonl` in
`runs/trials/pool-probe/<UTC timestamp>/`, each turn after a `probe` line naming its state and rep.
Calls go through the trial spend guard and onto the ledger as `trial`.

`--dry-run` lists the states and estimates the spend from Trace prices, with no calls.
`--analyze <run dir>` summarizes a run (pick stability, pool overlap, saturation, cost) with no calls;
add `--oracle` to score every pick's real Pair Scores against its Board (linxicon.com, no OpenRouter spend).
"""

from __future__ import annotations

import argparse
import csv
import itertools
import json
import statistics as st
import sys
from collections import Counter, defaultdict
from concurrent.futures import ThreadPoolExecutor
from contextlib import ExitStack
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import httpx

from linxicon_agent.agent.prompts import board_state
from linxicon_agent.env.environment import Game, Observation
from linxicon_agent.env.rules import LINK_THRESHOLD
from linxicon_agent.kb.store import KnowledgeBase
from linxicon_agent.runner import players
from linxicon_agent.runner.run_daily import DEFAULT_CONFIG, DEFAULT_RUNS, Config
from linxicon_agent.runner.spend import SpendCapReached, SpendGuard, spent
from linxicon_agent.trace.trace import TraceWriter, board_at, placements, read_trace, write_manifest

KS = (10, 20, 40, 80)
# Prices fitted on the Practice-eval J-off Traces (Nov 23): Haiku 5.5 per token, Jev per input token,
# and the tokens each Candidate adds to an LLM batch (completion) and to a Jev request (input).
LLM_PROMPT_USD, LLM_COMPLETION_USD, JEV_INPUT_USD = 0.10e-6, 0.50e-6, 0.042e-6
PROMPT_TOKENS, COMPLETION_PER_CANDIDATE, JEV_PER_CANDIDATE = 1250, 26, 200
BATCHES = 1.5  # a turn's mean batches, regeneration included (1.36 for J-off on Practice-eval), rounded up


@dataclass(frozen=True)
class State:
    id: str  # "<game>@<n>": the Practice-train Game and the Placements before the Board
    obs: Observation

    @property
    def sides(self) -> int:
        state = board_state(self.obs)
        return len(state["start_side"]) + len(state["target_side"])


MAX_SIDES = 12  # a mid-Game Board with more Side words is a long Game's, and costs one Jev request per word


def states(runs: Path, openings: int, mid: int) -> list[State]:
    """`openings` Practice-train (J) Games spread evenly over the Set, each at Placement 0, and mid-Game
    Boards (half its Placements) for the first `mid` of them that ran at least 6 and have at most
    MAX_SIDES Side words there."""
    games = sorted((runs / "practice-train" / "J").glob("*/trace.jsonl"))
    step = max(len(games) // openings, 1)
    chosen = games[::step][:openings]
    out = [_state(p, 0) for p in chosen]
    for p in chosen:
        if len([s for s in out if "@0" not in s.id]) == mid:
            break
        used = sum(1 for e in read_trace(p) if e["event"] == "placement")
        if used >= 6 and (s := _state(p, used // 2)).sides <= MAX_SIDES:
            out.append(s)
    return out


def _state(path: Path, n: int) -> State:
    events = read_trace(path)
    start = next(e for e in events if e["event"] == "game_start")
    board, links = board_at(events, n)
    return State(f"{path.parent.name}@{n}", Observation(
        start["tl"], start["br"], board, links, tuple(placements(events)[:n]), n, start["budget"] - n,
        "in_progress", None))


def estimate(probe_states: list[State], ks: tuple[int, ...], reps: int) -> float:
    total = 0.0
    for s, k in itertools.product(probe_states, ks):
        llm = PROMPT_TOKENS * LLM_PROMPT_USD + k * COMPLETION_PER_CANDIDATE * LLM_COMPLETION_USD
        jev = s.sides * k * JEV_PER_CANDIDATE * JEV_INPUT_USD
        total += BATCHES * (llm + jev)
    return total * reps


def run(args: argparse.Namespace, config: Config, probe_states: list[State], *,
        openrouter_transport: httpx.BaseTransport | None = None,
        jev_transport: httpx.BaseTransport | None = None) -> Path:
    now = datetime.now(UTC)
    run_dir = args.runs / "trials" / "pool-probe" / now.strftime("%Y%m%dT%H%M%SZ")
    run_dir.mkdir(parents=True)
    write_manifest(run_dir, player="pool-probe", trial=True, audit=False, generator="J", kb="none", ks=list(args.k),
                   reps=args.reps, states=[s.id for s in probe_states], purpose=args.purpose,
                   **{k: v for k, v in players.manifest_fields({"generator": "J"}).items() if k != "generator"})
    guard = SpendGuard(args.runs / "ledger.jsonl", cap_usd=config.trial_cap_usd, reserve_usd=config.reserve_usd,
                       trial=True)
    run_id = f"trial-pool-probe-{run_dir.name}"

    def one_k(k: int) -> str:
        settings = {"generator": "J", **({"k": k} if k != 10 else {})}
        with players.agent(settings, model=config.model, guard=guard, kb=KnowledgeBase.off(),
                           tags={"run": run_id, "player": f"pool-probe-k{k}"},
                           openrouter_transport=openrouter_transport, jev_transport=jev_transport) as agent, \
                TraceWriter(run_dir / f"k{k}.jsonl", player=f"pool-probe-k{k}", game=Game("practice"),
                            trial=True) as trace:
            for rep, s in itertools.product(range(args.reps), probe_states):  # reps outer: a cap-out stays balanced
                trace.write("probe", state=s.id, rep=rep, tl=s.obs.tl, br=s.obs.br, n=s.obs.placements_used)
                agent.reset()
                try:
                    agent.choose(s.obs, trace)
                except SpendCapReached:
                    return f"k={k}: spend cap reached at rep {rep}, state {s.id}"
                except Exception as exc:  # one failed turn (API error, CandidateExhausted) is a gap, not a stop
                    print(f"k={k} {s.id} rep {rep}: {type(exc).__name__}: {exc}", file=sys.stderr, flush=True)
            return f"k={k}: done"

    with ThreadPoolExecutor(max_workers=len(args.k)) as pool:  # one thread per k: an Agent isn't thread-safe
        for line in pool.map(one_k, args.k):
            print(line, flush=True)
    return run_dir


def load(run_dir: Path) -> dict[int, list[dict[str, Any]]]:
    """Per k, one row per probed turn: its state, rep, selection, pool and cost."""
    out: dict[int, list[dict[str, Any]]] = {}
    for path in sorted(run_dir.glob("k*.jsonl"), key=lambda p: int(p.stem[1:])):
        rows, probe = [], None
        for e in read_trace(path):
            if e["event"] == "probe":
                probe = e
            elif e["event"] == "turn" and probe is not None and e.get("selected"):
                pool = [c for c in e["candidates"] if c["filter_reason"] is None]
                picked = next(c for c in pool if c["word"] == e["selected"])
                rows.append({"state": probe["state"], "rep": probe["rep"], "selected": e["selected"],
                             "anchor": e["anchor"], "pool": {c["word"] for c in pool},
                             "regenerated": e["regenerated"], "V": picked["V"],
                             "p_both": picked["P_S"] * picked["P_T"], "P_S": picked["P_S"], "P_T": picked["P_T"],
                             "usd": e["llm"]["cost_usd"] + e["jev"]["cost_usd"]})
                probe = None
        out[int(path.stem[1:])] = rows
    return out


def _jaccard(a: set[str], b: set[str]) -> float:
    return len(a & b) / len(a | b) if a | b else 1.0


def summarize(by_k: dict[int, list[dict[str, Any]]], kind: str | None = None) -> list[dict[str, Any]]:
    """Per k: modal-pick share, distinct picks per state, pool overlap between reps, and saturation
    (distinct Candidates across all reps, and the share the last rep added). `kind`: opening, mid or None."""
    table = []
    for k, rows in by_k.items():
        rows = [r for r in rows if kind is None or (r["state"].endswith("@0")) == (kind == "opening")]
        per: dict[str, list[dict[str, Any]]] = defaultdict(list)
        for r in rows:
            per[r["state"]].append(r)
        modal, distinct, overlap, union, last_new = [], [], [], [], []
        for reps in per.values():
            if len(reps) < 2:
                continue
            picks = Counter(r["selected"] for r in reps)
            modal.append(picks.most_common(1)[0][1] / len(reps))
            distinct.append(len(picks))
            overlap.append(st.mean(_jaccard(a["pool"], b["pool"]) for a, b in itertools.combinations(reps, 2)))
            seen = set().union(*(r["pool"] for r in reps[:-1]))
            union.append(len(seen | reps[-1]["pool"]))
            last_new.append(len(reps[-1]["pool"] - seen) / max(len(reps[-1]["pool"]), 1))
        if not modal:
            continue
        table.append({"k": k, "states": len(modal), "turns": len(rows),
                      "modal_pick_share": round(st.mean(modal), 3), "distinct_picks": round(st.mean(distinct), 2),
                      "pool_overlap": round(st.mean(overlap), 3), "distinct_candidates": round(st.mean(union), 1),
                      "last_rep_new_share": round(st.mean(last_new), 3),
                      "regen_rate": round(st.mean(r["regenerated"] for r in rows), 3),
                      "mean_V": round(st.mean(r["V"] for r in rows), 3),
                      "mean_pred_both": round(st.mean(r["p_both"] for r in rows), 3),
                      "usd_per_turn": round(st.mean(r["usd"] for r in rows), 5)})
    return table


def oracle_scores(by_k: dict[int, list[dict[str, Any]]], probe_states: dict[str, State], cache: Path) -> None:
    """Add each pick's real Links: to the Anchor words, and to any Start Side and Target Side word."""
    from linxicon_agent.adapter.client import LinxiconClient
    from linxicon_agent.adapter.oracle import Oracle

    with LinxiconClient(None, min_gap=2.0) as client:
        oracle = Oracle(client, cache)
        for rows in by_k.values():
            for r in rows:
                state = board_state(probe_states[r["state"]].obs)
                try:
                    s = oracle.scores(r["selected"], state["start_side"] + state["target_side"])
                except Exception as exc:  # the dictionary refuses the word: a Refused Placement
                    print(f"{r['selected']}: {exc}", file=sys.stderr)
                    r.update(refused=True, links_S=False, links_T=False, links_anchor_both=False)
                    continue
                hit = {w for w, v in s.items() if v >= LINK_THRESHOLD}
                r.update(refused=False, links_S=bool(hit & set(state["start_side"])),
                         links_T=bool(hit & set(state["target_side"])),
                         links_anchor_both={r["anchor"]["start"], r["anchor"]["target"]} <= hit)


def summarize_oracle(by_k: dict[int, list[dict[str, Any]]]) -> list[dict[str, Any]]:
    table = []
    for k, rows in by_k.items():
        scored = [r for r in rows if "refused" in r]
        if not scored:
            continue
        table.append({"k": k, "picks": len(scored), "refused": round(st.mean(r["refused"] for r in scored), 3),
                      "links_any": round(st.mean(r["links_S"] or r["links_T"] for r in scored), 3),
                      "bridges_sides": round(st.mean(r["links_S"] and r["links_T"] for r in scored), 3),
                      "bridges_anchor": round(st.mean(r["links_anchor_both"] for r in scored), 3),
                      "pred_both": round(st.mean(r["p_both"] for r in scored), 3)})
    return table


def _write(table: list[dict[str, Any]], path: Path) -> None:
    if not table:
        return
    with path.open("w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(table[0]))
        w.writeheader()
        w.writerows(table)
    print(f"\n{path.name}")
    print(" | ".join(table[0]))
    for row in table:
        print(" | ".join(str(v) for v in row.values()))


def main(argv: list[str] | None = None, *, openrouter_transport: httpx.BaseTransport | None = None,
         jev_transport: httpx.BaseTransport | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--config", type=Path, default=DEFAULT_CONFIG)
    parser.add_argument("--runs", type=Path, default=DEFAULT_RUNS)
    parser.add_argument("--k", type=int, nargs="+", default=list(KS))
    parser.add_argument("--reps", type=int, default=8)
    parser.add_argument("--openings", type=int, default=20, help="opening Boards (Placement 0)")
    parser.add_argument("--mid", type=int, default=8, help="mid-Game Boards")
    parser.add_argument("--purpose", default="Stage A: pick stability vs pool size k")
    parser.add_argument("--dry-run", action="store_true", help="list states and estimate spend; no calls")
    parser.add_argument("--analyze", type=Path, metavar="RUN_DIR", help="summarize a run; no OpenRouter calls")
    parser.add_argument("--oracle", action="store_true", help="with --analyze: score picks on linxicon.com")
    args = parser.parse_args(argv)
    config = Config.load(args.config)

    if args.analyze:
        manifest = json.loads((args.analyze / "manifest.json").read_text())
        by_k = load(args.analyze)
        for kind in ("opening", "mid", None):
            _write(summarize(by_k, kind), args.analyze / f"summary-{kind or 'all'}.csv")
        if args.oracle:
            probe_states = {i: _state(args.runs / "practice-train" / "J" / i.split("@")[0] / "trace.jsonl",
                                      int(i.split("@")[1])) for i in manifest["states"]}
            oracle_scores(by_k, probe_states, args.runs / "oracle_cache.json")
            _write(summarize_oracle(by_k), args.analyze / "oracle.csv")
        return 0

    for k in args.k:
        players.check({"generator": "J", **({"k": k} if k != 10 else {})})
    probe_states = states(args.runs, args.openings, args.mid)
    cost = estimate(probe_states, tuple(args.k), args.reps)
    left = config.trial_cap_usd - spent(args.runs / "ledger.jsonl", trial=True)
    print(f"{len(probe_states)} states ({sum(s.id.endswith('@0') for s in probe_states)} openings), "
          f"k = {', '.join(map(str, args.k))}, {args.reps} reps: {len(probe_states) * len(args.k) * args.reps} turns")
    print(f"estimated spend ${cost:.2f}; trial cap left ${left:.2f}")
    if args.dry_run:
        for s in probe_states:
            print(f"  {s.id:8} {s.obs.tl}/{s.obs.br}, {s.sides} Side words")
        return 0
    if cost > left:
        parser.error(f"estimated ${cost:.2f} is over the ${left:.2f} left under the trial cap")
    run_dir = run(args, config, probe_states, openrouter_transport=openrouter_transport, jev_transport=jev_transport)
    print(f"wrote {run_dir}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
