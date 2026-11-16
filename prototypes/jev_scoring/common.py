"""PROTOTYPE, throwaway. Shared helpers for the Jev-scoring prototype (ticket #7).

The update-semantics oracle is used here OFFLINE ONLY, to label data. Players never call it.
"""

import json
import os
import re
import time
import urllib.request
from pathlib import Path

HERE = Path(__file__).parent
THRESHOLD = 0.3995
UA = "Mozilla/5.0 (linxicon-agent prototype; offline calibration)"
SEMANTICS_ID = "e9d3b0d5dd4481260a5fcd7bcea33c42ae11b3bd9c026f68d8c95330ee2a8d28"  # as served 2026-11-16
_cache_path = HERE / "oracle_cache.json"
_cache = json.loads(_cache_path.read_text()) if _cache_path.exists() else {}


def key():
    k = os.environ.get("OPENROUTER_API_KEY", "").strip()
    return k or (Path.home() / ".config/jev/openrouter_key").read_text().strip()


def oracle(board, word):
    """Exact Linxicon score of `word` against each board word: {board_word: score}."""
    todo = [w for w in board if f"{word}|{w}" not in _cache]
    if todo:
        inner = {"t": 9, "i": 1, "a": [{"t": 1, "s": w} for w in todo], "o": 0}
        body = {"t": {"t": 9, "i": 0, "a": [inner, {"t": 1, "s": word}], "o": 0}, "f": 127, "m": []}
        req = urllib.request.Request(
            "https://linxicon.com/_server?id=" + SEMANTICS_ID,
            data=json.dumps(body).encode(),
            headers={"X-Server-Id": SEMANTICS_ID, "X-Server-Instance": "server-fn:0",
                     "Content-Type": "application/json", "Origin": "https://linxicon.com", "User-Agent": UA},
        )
        text = urllib.request.urlopen(req, timeout=30).read().decode()
        # edge endpoints are in alphabetical order, so the board word may be `from` or `to`
        edges = re.findall(r'from:"node-([a-z]+)",to:"node-([a-z]+)",color:"[^"]*",score:([-\d.e]+)', text)
        got = {(b if a == word else a): float(s) for a, b, s in edges}
        for w in todo:
            _cache[f"{word}|{w}"] = got.get(w, 0.0)
        _cache_path.write_text(json.dumps(_cache))
        time.sleep(1)  # ~1 s rate limit, per the Environment decision
    return {w: _cache[f"{word}|{w}"] for w in board}


def chat(messages, model="anthropic/claude-haiku-5.5", **kw):
    body = {"model": model, "messages": messages, "reasoning": {"enabled": False}, **kw}
    req = urllib.request.Request(
        "https://openrouter.ai/api/v1/chat/completions", data=json.dumps(body).encode(),
        headers={"Authorization": f"Bearer {key()}", "Content-Type": "application/json"},
    )
    return json.load(urllib.request.urlopen(req, timeout=120))


def read_jsonl(path):
    return [json.loads(l) for l in Path(path).read_text().splitlines() if l.strip()]


def write_jsonl(path, rows):
    Path(path).write_text("".join(json.dumps(r) + "\n" for r in rows))
