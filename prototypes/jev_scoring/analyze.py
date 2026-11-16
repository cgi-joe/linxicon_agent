"""PROTOTYPE, throwaway. Compare Jev designs against the oracle labels; prints a report.

    python analyze.py > report.txt
"""

import random
from statistics import mean

from common import HERE, THRESHOLD, read_jsonl

turns = read_jsonl(HERE / "turns.jsonl")
truth = {(c, w): t["scores"][c][w] for t in turns for c in t["candidates"] for w in t["board"]}


def preds(design):
    p = {}
    for r in read_jsonl(HERE / f"jev_{design}.jsonl"):
        if "error" in r:
            continue
        if design == "turn_batched":
            t = turns[r["turn"]]
            for j, c in enumerate(t["candidates"]):
                p[(c, r["board_word"])] = r["answers"][f"c{j}"]["noul"]
        else:
            a = next(iter(r["answers"].values()))
            p[tuple(r["pair"])] = a["noul"] if a["type"] == "noul" else a["score"] / (len(a["legend"]) - 1)
    return p


def auc(pos, neg):
    return mean(1.0 if x > y else 0.5 if x == y else 0.0 for x in pos for y in neg)


def spearman(xs, ys):
    def rank(v):
        order = sorted(range(len(v)), key=v.__getitem__)
        r = [0] * len(v)
        for i, k in enumerate(order):
            r[k] = i
        return r
    rx, ry = rank(xs), rank(ys)
    mx, my = mean(rx), mean(ry)
    num = sum((a - mx) * (b - my) for a, b in zip(rx, ry))
    return num / (sum((a - mx) ** 2 for a in rx) * sum((b - my) ** 2 for b in ry)) ** 0.5


def pair_report(name, p):
    keys = [k for k in truth if k in p]
    y = [truth[k] >= THRESHOLD for k in keys]
    x = [p[k] for k in keys]
    pos = [a for a, b in zip(x, y) if b]
    neg = [a for a, b in zip(x, y) if not b]
    print(f"\n## {name}: {len(keys)} pairs, {len(pos)} true links ({len(pos) / len(keys):.0%})")
    print(f"AUC {auc(pos, neg):.3f}   Brier {mean((a - b) ** 2 for a, b in zip(x, y)):.3f}   "
          f"Spearman vs raw score {spearman(x, [truth[k] for k in keys]):.3f}")
    print("thr   flagged  precision  recall")
    for thr in (0.2, 0.3, 0.4, 0.5, 0.6, 0.7, 0.8, 0.9):
        tp = sum(a >= thr and b for a, b in zip(x, y))
        fl = sum(a >= thr for a in x)
        print(f"{thr:.1f}   {fl:7d}  {tp / fl if fl else 0:9.2f}  {tp / len(pos):6.2f}")
    print("calibration (bin: mean pred -> actual link rate, n)")
    for lo in (0, .1, .2, .3, .4, .5, .6, .7, .8, .9):
        b = [(a, c) for a, c in zip(x, y) if lo <= a < lo + .1 or (lo == .9 and a == 1)]
        if b:
            print(f"  [{lo:.1f},{lo + .1:.1f})  {mean(a for a, _ in b):.2f} -> {mean(c for _, c in b):.2f}  n={len(b)}")


def selection(p):
    """Per turn: pick the Candidate with the most expected links. Score by true outcomes."""
    out = {"links>=1": [], "links_target": [], "n_links": []}
    for t in turns:
        def exp(c):
            return sum(p.get((c, w), 0) for w in t["board"])
        c = max(t["candidates"], key=exp)
        s = t["scores"][c]
        out["links>=1"].append(any(v >= THRESHOLD for v in s.values()))
        out["links_target"].append(s[t["target"]] >= THRESHOLD)
        out["n_links"].append(sum(v >= THRESHOLD for v in s.values()))
    return {k: mean(v) for k, v in out.items()}


def baseline(pick):
    out = {"links>=1": [], "links_target": [], "n_links": []}
    for t in turns:
        s = t["scores"][pick(t)]
        out["links>=1"].append(any(v >= THRESHOLD for v in s.values()))
        out["links_target"].append(s[t["target"]] >= THRESHOLD)
        out["n_links"].append(sum(v >= THRESHOLD for v in s.values()))
    return {k: mean(v) for k, v in out.items()}


def avg_random():
    rows = [baseline(lambda t: random.Random(i * 97 + hash(t["start"])).choice(t["candidates"])) for i in range(200)]
    return {k: mean(r[k] for r in rows) for k in rows[0]}


print(f"# Jev link-prediction prototype: {len(turns)} turns, {sum(len(t['candidates']) for t in turns)} Candidates")
designs = {}
for d in ("pair_noul", "pair_score", "turn_batched"):
    try:
        designs[d] = preds(d)
        pair_report(d, designs[d])
    except FileNotFoundError:
        pass

print("\n## Turn-level pick (one Candidate per turn), true outcomes")
print(f"{'picker':<16}{'P(>=1 link)':>12}{'P(links target)':>17}{'mean links':>12}")
rows = {"oracle best": baseline(lambda t: max(t["candidates"], key=lambda c: (
            sum(v >= THRESHOLD for v in t["scores"][c].values()), max(t["scores"][c].values())))),
        "LLM first (b-ish)": baseline(lambda t: t["candidates"][0]),
        "random": avg_random()}
rows.update({f"jev {d}": selection(p) for d, p in designs.items()})
for name, r in rows.items():
    print(f"{name:<16}{r['links>=1']:>12.2f}{r['links_target']:>17.2f}{r['n_links']:>12.2f}")
