# How Linxicon decides whether a link is accepted

Answers [#2](https://github.com/cgi-joe/linxicon_agent/issues/2). Researched 2026-11-16 against linxicon.com (FAQ, Instructions, server-rendered game pages, and the production JS bundle). Glossary terms follow `CONTEXT.md`.

Bundle files cited are under `https://linxicon.com/_build/assets/`; hashed names will change when the site redeploys.

## Summary

- **Link rule:** a link forms between a newly placed word and a word already on the board when their relationship score is **≥ 0.3995**. Each word keeps only its **5 strongest** qualifying links. A link survives if it is in the top 5 for **at least one** of its two endpoints, so stronger later links can evict older ones.
- **Score:** the maximum of three signals: ConceptNet Numberbatch vectors, WordNet relations between senses, and shared WordNet topics (counted only when the vectors also show some similarity). Some WordNet relations get fixed scores. It is deterministic: the same pair gets the same score for every Player.
- **Placements:** a word is refused outright, without touching the board, if it is invalid or a duplicate. A valid word that forms **zero links is still placed on the board** and uses up board space.
- **Win:** the two corner words (the start and target words) become connected by a path of links. That path is the Chain.
- **Loss / Placement Budget:** the game ends at **50 words on the board, corners included**. That gives at most 48 accepted Placements, counting zero-link ones. Refused words do not count toward the limit.
- **Daily vs Demo:** same rules and scoring. The Daily Game (`/play/daily`) has a numbered fixed pair and a Clue button once 25 words are on the board. The Demo Game ("practice", `/play/practice`) is a random pair with no clues.

## Link rule (primary sources)

1. **Threshold.** The FAQ, Q2, says: "The minimum score is about 40% (the exact cutoff is 39.95%)". The bundle agrees: `constants-zpZLAM5U.js` defines `n=.3995` (exported as `a`) and `A=Math.round(n*100)` for display.
2. **Top-5 pruning.** The FAQ, Q2, says: "Linxicon keeps a link if it is among the 5 strongest qualifying links for at least one of its words. As you add stronger links, an older one can disappear." In the bundle, `constants` has `E=5` (exported as `T`), and `datetime-Biz2F2GU.js` `function us(n)` does the pruning:
   - it keeps edges with `score >= 0.3995`;
   - for each node it sorts that node's edges by score and takes `slice(0,5)`;
   - an edge is included if it appears in either endpoint's top 5, and every other edge is removed from the graph.
   This runs on every Placement over the union of old and new edges (`function Gc`). An eviction can therefore break a path that existed before. This is **inferred** from the code: the win check reruns over the pruned edges after each Placement.
3. **Scoring.** FAQ, Q3, gives the three signals and the max rule quoted in the summary. The FAQ calls the score "a game relationship score, not a probability". Q4 adds that all senses of a word are considered, so polysemy can create surprising links.

## What one Placement does

From `gameLoader-CEak9TAu.js` (the submit handler `k`) and `datetime-Biz2F2GU.js` (`Gc`):

1. The client normalises input with `trim().toLowerCase()`.
2. It calls the `validate-word` server function. On a validation failure it shows the returned message, and the word is **not** placed.
3. If the word is already on the board it shows `"<word>" already added.`, and the word is not placed.
4. Otherwise it calls `submit-linxicon-practice-word` (Demo) or `submit-linxicon-daily-word` (Daily) with `{playId, word, baseRevision, idempotencyKey[, roundId]}`. The session schema restricts words to `/^[a-z]{3,15}$/`.
5. The server replies with one of these kinds:
   - `rejected`, with `reason` = `duplicate_word` | `invalid_word` | `stale_round`;
   - `stale`;
   - `updated` / `replayed`, with `acceptedWord.connections: [{word, score}]`, a new `revision`, and `status` (`in_progress` | `won` | `lost`).
6. `Gc` always adds the new word as a node (`f.push(g)`), even when `newConnections` is empty. A valid word with no qualifying links therefore sits on the board unconnected. Instructions page: "a word that forms no links needs a different connection."

**Word validity** (FAQ, Q6): 3–15 letters. No profanity, proper nouns, hyphenated words, or contractions. `constants` has `C=15`.

**Per-Placement feedback available to a Player:**
- whether the word was refused, with a reason;
- the list of links it formed, each with its score;
- the server's game `status`.

The board also stores per-word `similarities` lists, which the UI shows as "relationship scores" when a word is clicked. In the server-rendered state these include **sub-threshold** scores: the starter pair `oil`/`release` showed `score: 0.023`. **Inferred, not verified:** whether `acceptedWord.connections` also includes sub-threshold scores for new words. Only edges ≥ 0.3995 become links either way, because `us` filters on the threshold. If sub-threshold scores do come back, the agent gets a graded signal from failed Placements. That is worth confirming with a live Placement.

## Win and loss

- **Win.** After each Placement, `Ze`/`_e` searches for a path between `node-<tl>` and `node-<br>` over the included edges. A non-empty path means a win. With sessions, the server's `status === "won"` is authoritative. The shortest path is shown, and "path average score" (`zc`: mean link score along the path) is reported. FAQ, Q1: the goal is "as few words as necessary", with "average connection" as a secondary challenge.
- **Loss.** FAQ, Q5: "a maximum of 50 words on the board before the game ends". In code, `constants` `O=50` and game over is `words.length >= 50`. `words` includes the two corner words, so the cap is **48 Placements that reach the board**. Refused Placements (invalid or duplicate) never reach the board and do not count. **Inferred:** nothing in the client caps refused submissions.
- **Placement Budget implication.** The game's own budget is 48 board words. Our Placement Budget (`CONTEXT.md`) counts *all* Placements, including refused ones, so it is a separate, project-defined limit. It should be ≤ 48 to stay inside the game's cap.

## Daily Game vs Demo Game

| | Daily Game | Demo Game ("practice") |
|---|---|---|
| Route | `/play/daily` | `/play/practice` |
| Pair | fixed per day, numbered (e.g. `gameId:1008`, `permanent` → `suggest` on 2026-11-16) | random per round (e.g. `oil` → `release`) |
| Server call | `submit-linxicon-daily-word` | `submit-linxicon-practice-word` (+ `roundId`) |
| Clue | button appears at 25 board words (`constants` `R=25`, FAQ Q7). The clue is a word another player used to beat today's game | none (FAQ Q7, Instructions) |
| Account | anonymous guest works (`playerId` cookie, `twlId:""`) | anonymous works |
| Rules / scoring | identical | identical |

Both pages server-render the full initial state (`starters`, `words` with similarities, `connections`, and a session `{playId, revision, status}`), and plain `curl` with no login receives it. This shows the game is reachable over HTTP without a browser. The word submissions themselves go through SolidStart server functions (`/_server`, keyed by hashed function IDs in the bundle, with a seroval-encoded payload). **Inferred:** driving them directly is feasible but brittle across redeploys. A headless browser that types into the `guess` input and reads the board state is the more robust Environment adapter.

**Inferred:** the Daily Game is one play per day per guest player. A Clue gives away a word that solved the Daily Game, so for clean comparison between Players our Daily runs should never use Clues.

## Implications for the design

- Using Jev (or embeddings) as a proxy for the game score is reasonable. The real score is a **max** over vector and WordNet signals, so WordNet-only relations such as hypernyms or rare senses can pass even when the vector similarity is low. That suggests generating Candidates from WordNet relations as well as from association.
- Zero-link Placements are not free: each one uses up board space. Pre-filtering Candidates on predicted score is directly valuable.
- Top-5 eviction penalises piling words around a hub. Chain-shaped play is safer, as the FAQ says.
- Only the start and target corner words matter for the win. No intermediate words are fixed.
