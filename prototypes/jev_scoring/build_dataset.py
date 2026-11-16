"""PROTOTYPE, throwaway. Build labeled turns for calibrating Jev questions.

For each Demo pair: play STEPS simulated turns. Each turn Haiku proposes 10 Candidates, the
offline oracle scores every Candidate against every Board word, and the Candidate with the most
links (ties: highest score) is placed. Every turn is written to turns.jsonl.
Simulation ignores top-5 pruning (boards stay small here).

    python build_dataset.py
"""

import json
import re

from common import HERE, THRESHOLD, chat, oracle, write_jsonl

STEPS = 3
PROMPT = """You are playing Linxicon, a word-bridging game. Two words start on the board: START "{start}" and TARGET "{target}".
Each word you place links to every board word it is strongly semantically related to (synonym, hypernym/hyponym, part/whole, same topic, strong association). Win by forming a chain of links from START to TARGET in as few words as possible.

Board words so far: {board}
Linked so far: {links}

Propose 10 different single English words (lowercase letters only, 3-15 letters, no proper nouns) to place next, best first. Reply with only a JSON array of 10 strings."""


def links_of(board, scores):
    return [f"{a}-{b}" for (a, b), s in scores.items() if s >= THRESHOLD]


def main():
    pairs = [l.split() for l in (HERE / "pairs.txt").read_text().splitlines() if l.strip()]
    turns = []
    for start, target in pairs:
        board, pair_scores = [start, target], {}
        pair_scores[(start, target)] = oracle([target], start)[target]
        for step in range(STEPS):
            msg = PROMPT.format(start=start, target=target, board=", ".join(board),
                                links=", ".join(links_of(board, pair_scores)) or "none")
            for _ in range(3):
                try:
                    text = chat([{"role": "user", "content": msg}], temperature=1.0)["choices"][0]["message"]["content"]
                    cands = [w.lower() for w in json.loads(re.search(r"\[.*?\]", text, re.S).group())]
                    break
                except Exception as e:  # prototype: retry a malformed reply
                    print("retry:", e, flush=True)
            cands = [w for w in dict.fromkeys(cands) if re.fullmatch(r"[a-z]{3,15}", w) and w not in board][:10]
            labels = {c: oracle(board, c) for c in cands}
            turns.append({"start": start, "target": target, "step": step, "board": list(board),
                          "links": links_of(board, pair_scores), "candidates": cands, "scores": labels})
            best = max(cands, key=lambda c: (sum(s >= THRESHOLD for s in labels[c].values()), max(labels[c].values())))
            for w, s in labels[best].items():
                pair_scores[(best, w)] = s
            board.append(best)
            print(start, target, step, best, {w: round(s, 2) for w, s in labels[best].items()}, flush=True)
    write_jsonl(HERE / "turns.jsonl", turns)


if __name__ == "__main__":
    main()
