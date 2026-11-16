"""PROTOTYPE, throwaway. Run each Jev question design over turns.jsonl and write jev_<design>.jsonl.

    python run_jev.py pair_noul pair_score turn_batched
"""

import json
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from common import HERE, key, read_jsonl, write_jsonl

sys.path.insert(0, str(Path.home() / ".claude/skills/jev/scripts"))
from jev import post  # noqa: E402

MODEL = "typesafe/jev-1.13"
QUESTIONS = json.loads((HERE / "questions.json").read_text())


def pair_requests(turns, qid):
    seen = {}
    for t in turns:
        for c in t["candidates"]:
            for w in t["board"]:
                seen[(c, w)] = {"state": {"word_a": c, "word_b": w}, "questions": {qid: QUESTIONS[qid]}}
    return [({"pair": list(k)}, v) for k, v in seen.items()]


def turn_requests(turns):
    reqs = []
    for i, t in enumerate(turns):
        for w in t["board"]:
            qs = {}
            for j in range(len(t["candidates"])):
                q = json.loads(json.dumps(QUESTIONS["turn_batched"]).replace("{i}", str(j)))
                qs[f"c{j}"] = q
            reqs.append(({"turn": i, "board_word": w},
                         {"state": {"board_word": w, "candidates": t["candidates"]}, "questions": qs}))
    return reqs


def run(design, turns):
    reqs = turn_requests(turns) if design == "turn_batched" else pair_requests(turns, design)
    k = key()

    def one(item):
        meta, body = item
        try:
            r = post({"model": MODEL, **body}, k)
            return {**meta, "answers": r["answers"], "tokens": r["usage"].get("input_tokens"),
                    "cost": r["usage"].get("cost"), "model": r.get("model")}
        except Exception as e:  # prototype: record and move on
            return {**meta, "error": str(e)}

    with ThreadPoolExecutor(max_workers=16) as pool:
        rows = list(pool.map(one, reqs))
    write_jsonl(HERE / f"jev_{design}.jsonl", rows)
    print(design, len(rows), "requests,", sum("error" in r for r in rows), "failed, $",
          round(sum(r.get("cost") or 0 for r in rows), 5))


if __name__ == "__main__":
    turns = read_jsonl(HERE / "turns.jsonl")
    for d in sys.argv[1:]:
        run(d, turns)
