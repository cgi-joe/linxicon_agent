# Can Linxicon be played programmatically, by 11 Players on the same Daily Game?

Research for [#3](https://github.com/cgi-joe/linxicon_agent/issues/3). Investigated 2026-11-16 against the live site (`https://linxicon.com`), its HTML, and its JS bundles (build served that day). Terms follow `CONTEXT.md`.

**Method and limits.** I read the served HTML and the client bundles under `/_build/assets/`, and I made a few direct calls. For the **Daily Game** I only loaded `/play/daily` with two throwaway cookie jars and **submitted nothing**. Today's start and target words are deliberately left out of this file. On **Demo Games** I made a handful of calls: loads, one retry, and one Placement. Each claim below is tagged:
- **[observed]**: I saw it in an HTTP response.
- **[code]**: read from the client bundle.
- **[site text]**: from the FAQ or Instructions pages.
- **[inferred]**: my conclusion, not directly verified.

> Naming: the site calls Demo Games **"Practice"** (route `/play/practice`, `gameType:"practice"`). The Daily Game is `gameType:"game"` with a numeric `gameId` (today: **#1008**).

## Answer in brief

| Question | Answer |
|---|---|
| API or browser? | Both work. The UI is a SolidStart app that calls **server functions**: `POST /_server?id=<hash>`. A non-browser client can call these directly; I did this for a Demo Placement [observed]. Playwright also works, but it is not required. |
| Auth? | **None required.** On first visit the server sets an anonymous `player` cookie (a UUID, HttpOnly, 1-year). That cookie is the Player's identity. An optional Trainwreck Labs account (`twlId`) exists but is not needed [observed]. |
| Same Daily Game, many independent plays? | **Yes.** Each fresh cookie jar gets the same start/target pair, a new `playId`, and a fresh `in_progress` session with revision 0. A session persists across reloads only for that cookie [observed]. So 11 Players means 11 cookie jars. |
| Demo Game generation / limits / replay | Each cookie gets a server-chosen random pair. There is no seed or URL parameter [code, observed]. "Retry" on your **own** round replays the **same pair** with a new `roundId`. Retrying another cookie's `roundId` is ignored [observed]. I saw no rate limiting during light use [observed], but I did not stress-test it. |
| ToS / robots | No ToS page exists (`/terms`, `/tos`, `/terms-of-service` all return 404) [observed]. `/robots.txt` returns 404, so there are no crawl rules [observed]. The privacy policy covers only analytics, ads, and a Discord bot, and says nothing about automation [observed]. The site is ad-supported (NitroPay). |

## Transport details

- **Framework:** SolidStart/Solid. The hydration markers are `_$HY` and `$R[...]`. Hosting is Railway behind Cloudflare [observed headers].
- **Routes** [code, `entry-client-*.js`]: `/`, `/play/daily`, `/play/practice`, `/game/:gameid` (redirects to daily or practice), `/profile`, `/faq`, `/instructions`.
- **Initial state is server-rendered** into the page. A plain `GET /play/daily` or `GET /play/practice` returns `starters:{tl,br,similarity}`, `words`, `connections`, `gameId`, `gameType`, and `dailySession` / `practiceSession`. These hold `{playId, roundId?, revision, status}` [observed]. No RPC is needed to read state.
- **RPC format** [code, `server-runtime-*.js`]:
  - Request: `POST /_server?id=<id>` with headers `X-Server-Id: <id>`, `X-Server-Instance: server-fn:N`, and `Content-Type: application/json`.
  - Body: the argument array serialised with **seroval** (`toJSONAsync`). Form actions instead send `multipart/form-data`.
  - Response: a seroval JS payload (`text/javascript`), with `X-Error: true` on errors.
- **Server function IDs are 64-hex content hashes** that will change on redeploy. Each one is registered next to a stable name in the bundle, e.g. `Y("b797…"),Wt=Se(Tt,"submit-linxicon-practice-word")` [code]. **An adapter should discover IDs by name at startup** instead of hard-coding them [inferred].

Server functions found (`gameLoader-*.js`, `MiniStats-*.js`):

| Name | Purpose |
|---|---|
| `linxicon-game` | Load the game ({gameId:"daily" or "practice"}) |
| `submit-linxicon-daily-word` | Daily Placement: `{playId (24 hex), gameNumber, word /^[a-z]{3,15}$/, baseRevision, idempotencyKey, recoveryAttempt}` |
| `submit-linxicon-practice-word` | Demo Placement: `{playId, word, baseRevision, idempotencyKey, roundId}` |
| `validate-word` | Returns an error string or `undefined` (e.g. `"xq" is too short`) [observed] |
| `update-semantics` | **Stateless** `(boardWords[], newWord)` → scores against every board word [observed] |
| `get-linxicon-clue` | Daily clue (UI shows it after 25 words) |
| `update-linxicon-game`, `get-stats`, `reset-linxicon-stats` | Persisting the finished game; stats |
| `new-` / `resume-` / `retry-linxicon-practice` | Demo Game round control (form actions, `source=practice`, `roundId`) |

**Placement response** (a Demo Placement, observed):
```
{kind:"updated", playId, revision:1, status:"in_progress",
 acceptedWord:{word:"church", degrees:{tl:-1,br:-1},
   connections:[{word:"politician",score:0.0346},{word:"mission",score:0.2487}], acceptedAt}, result:null}
```
- Other outcomes [code]:
  - `kind:"rejected"` with `reason` set to `duplicate_word`, `invalid_word`, or `stale_round`.
  - `kind:"stale"` when `baseRevision` is out of date.
  - `kind:"replayed"` when an `idempotencyKey` is reused.
- `status` takes the values `in_progress`, `won`, and `lost`.
- Scores below the link cutoff are still returned [observed]. That is richer feedback than the UI's drawn links.

## Game rules relevant to the Environment

- **Link threshold:** 0.3995 (`constants-*.js`: `n=.3995`) [code]. The FAQ confirms "exact cutoff is 39.95%" [site text].
- **Link pruning:** a link survives only if it is in the top 5 qualifying links of at least one of its two words [site text] (constant `5` in the same file [code]).
- **Board cap:** 50 words, including the 2 starters, then the game ends as a loss [site text, code const `50`]. That is a natural **Placement Budget** of 48 valid Placements [inferred].
  - A valid word that forms no link still occupies the board [site text].
  - Words rejected as invalid or duplicate are not added and return `rejected` [code].
- **Word rules:** 3–15 lowercase letters only (`/^[a-z]{3,15}$/`). No profanity, proper nouns, hyphens, or contractions [code, site text].
- **Scoring:** the score is the maximum of three signals: ConceptNet Numberbatch vectors, WordNet relations, and shared WordNet topics. It is deterministic per word pair, whoever is playing [site text].
- **Clue (Daily only):** offered after 25 words. It suggests "a word that another player has used to beat today's game" [site text]. It is not available in Practice.
- **Daily rollover:** at 18:10 UTC the home page said "A new game will start in 5h 49m", which points to **00:00 UTC** [observed, rollover time inferred].

## Implications for the plan (flagged)

1. **The Daily Game is not one-shot per person.** Any fresh cookie jar is a fresh attempt, so the 11-Player design works.
   - It also means "scarcity" comes from **one pair per day**, not one attempt per day. Nothing technical stops re-running a Player on today's pair.
   - The experiment protocol, not the site, has to enforce one Daily attempt per Player per day [inferred].
2. **`update-semantics` is a free, stateless oracle for the game's own scoring function.** It returns exact link scores for any word against any word list, with no game state needed [observed].
   - An agent that calls it would no longer need Jev to estimate links, and could search Candidates against the true metric before placing them.
   - **The plan must decide whether Players may use it.** Recommendation: forbid it for Players and allow it only for offline analysis or Environment simulation.
   - The same applies to `get-linxicon-clue`. It leaks other humans' solutions and should be disabled for agents.
3. **Placement feedback includes sub-threshold scores** [observed]. The Environment interface should decide whether Players see raw scores or only accept/link outcomes, and give every Player the same view (including the human, whose UI shows scores in the sidebar).
4. **Shared Demo Games for all Players** have no seed mechanism. Two options:
   - (a) **One shared cookie, run sequentially.** Play the round, `retry-linxicon-practice` with that `roundId`, and the next Player gets the same pair [observed]. Players cannot run concurrently on one cookie: the `stale` / `stale_round` responses guard against it [code].
   - (b) **Record a pool of `(tl, br)` pairs** and simulate offline using `update-semantics` scores [inferred].
5. **Hygiene and etiquette:**
   - Our automated Daily plays create real `playId`s and probably feed global stats, and possibly the clue pool from winning plays [inferred].
   - Keep volume modest, and consider telling the developer (Discord `discord.gg/Xpyy8dCr9g` or the contact form). Nothing forbids automation, but the site is a small ad-funded project.
   - I observed no Cloudflare bot challenge with plain `curl`/Node `fetch`. That could change [inferred].
6. **Adapter recommendation:**
   - Use a plain HTTP client, with no browser, for agents and baselines:
     1. `GET` the page to obtain the cookie and the initial state.
     2. Call the server functions, with IDs discovered by name from the bundle.
     3. Encode seroval for flat argument objects (the format is simple: see below), and decode responses with the `seroval` npm package or a small parser.
   - Use the real browser UI for the human Player. Their final state can be read back by `GET`ting the page with their cookie.
   - Playwright is a fallback if the RPC surface changes.

Seroval encoding of `[{playId:"…", word:"church", baseRevision:0, …}]` (from `seroval@1` `toJSONAsync`):
```json
{"t":{"t":9,"i":0,"a":[{"t":10,"i":1,"p":{"k":["playId","word","baseRevision","idempotencyKey","roundId"],
 "v":[{"t":1,"s":"…"},{"t":1,"s":"church"},{"t":0,"s":0},{"t":1,"s":"…"},{"t":1,"s":"…"}]},"o":0}],"o":0},"f":127,"m":[]}
```

## Sources

- `https://linxicon.com/` and the response headers (`set-cookie: player=…`), `/play/practice`, and `/play/daily` (loaded only, never submitted to).
- `https://linxicon.com/faq`, `/instructions`, `/about`, `/privacy-policy`, and `/robots.txt` (404).
- Bundles: `/_build/assets/entry-client-ClHWkfVo.js`, `server-runtime-Bx1ehxC4.js`, `gameLoader-CEak9TAu.js`, `MiniStats-DK9xuBaW.js`, `_gameid_-BeBOvjrl.js`, `constants-zpZLAM5U.js`. Hashes are as served on 2026-11-16 and will change on redeploy.
