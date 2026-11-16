# Can past Daily Games still be played?

Research for [#11](https://github.com/cgi-joe/linxicon_agent/issues/11). Investigated 2026-11-16 against the live site (`https://linxicon.com`), its JS bundles (build served that day), and the Internet Archive. It builds on `docs/research/linxicon-automation.md` (branch `research/linxicon-automation`). Terms follow `CONTEXT.md`.

**Method and limits.** I used fresh anonymous `player` cookies and made direct `POST /_server` calls. I made **no Placement on any game**. To test the submit endpoint safely I sent one nonsense word (`qzxqzv`), which the server rejects before anything reaches the board. Today's Daily Game (#1008) was only loaded, never changed. Tags:
- **[observed]**: seen in an HTTP response.
- **[code]**: read from the client bundle.
- **[archive]**: from a Wayback Machine snapshot.
- **[inferred]**: my conclusion, not directly verified.

## Answer in brief

**No.** Only the current Daily Game can be opened or played. Every route I tried for an earlier number, in the UI or in the API, sends you back to today's game. The site has no archive.

| Question | Answer |
|---|---|
| Open a past Daily Game by URL? | **No.** `/game/1000`, `/game/1`, and even `/game/1008` all return `307 → /play/daily`, which serves today's game [observed]. Query strings such as `?game=1000`, `?gameId=1000`, and `?date=2026-11-08` are ignored [observed]. `/archive`, `/play/archive`, `/play/daily/1000`, `/history`, and `/sitemap.xml` all return 404 [observed]. |
| Open one via the API? | **No.** The loader server function `linxicon-game` takes `{gameId, search}` [code]. With `gameId:"daily"` or `"1008"` (today's number as a string) it returns game #1008. With `1000`, `"1000"`, `"game"`, `"archive"`, or `"daily-1000"` it returns a serialized `302 Location: /play/daily` [observed]. Any `search` string has no effect [observed]. |
| Place on one via the API? | **No.** `submit-linxicon-daily-word` with a valid, fresh `playId` and `gameNumber:1000` returns `{kind:"rejected", reason:"play_not_found"}`. The same call with `gameNumber:1008` gets as far as word validation (`reason:"invalid_word"`) [observed]. So plays are keyed by `(playId, gameNumber)`, and only the loader creates a play, which it does for today's number only [inferred from both]. |
| How far back? | Not applicable: zero days back. |
| Same pair as the original day? Clues and outcomes? | You can't replay a past game, so this cannot be tested. |
| Is there a public archive elsewhere? | I found no archive or community list of past pairs (web search; the FAQ and Instructions pages say nothing about past games) [observed]. |

## Recovering past pairs (partial)

The Wayback Machine has only three snapshots of `/play/daily` [archive, CDX API]. Its many snapshots of the home page `/` don't include the pair [archive].

| Snapshot (UTC) | Game | Start (tl) / Target (br) |
|---|---|---|
| 2026-10-06 16:16 | (no game state in the snapshot) | n/a |
| 2026-10-10 08:02 | #971 | competition / billion |
| 2026-10-11 11:12 | #972 | legislation / stair |

- These numbers match **one Daily Game per day**: #971 + 37 days = #1008 on 2026-11-16 [inferred].
- Counting back, #1 fell around 2024-02-13 [inferred]. The earliest home-page snapshot in the new format, from 2024-03-06, fits that.
- A recovered pair can still be played **offline**. The stateless `update-semantics` oracle scores any words with no game state. But that is a simulation, not the real site: there is no win record and no clue [inferred].

## Implications for the plan (flagged)

1. **The shared, fixed test set on the live site is only the Daily Games that fall within the project window** (~1 per day, so ~19 if that is the window). Past puzzles won't enlarge it.
   - **Start early:** each day that goes unrecorded is a puzzle lost for good.
2. **Record each day's pair** (`gameId`, `tl`, `br`) as soon as the game rolls over at 00:00 UTC. This builds our own archive.
   - It makes later offline replays possible, using `update-semantics`, whether as Environment simulation or extra evaluation (if the plan allows that oracle offline).
3. **The Daily-learned Knowledge Base condition** can only learn from Daily Games played live during the window. There is no back catalogue to pre-train or pre-test on.
4. **For larger samples, use Demo Games** (random pairs, with Retry to replay the same pair; see the automation findings) or offline-simulated recorded pairs. Daily Games stay the small, shared, real-site test set.

## Sources

- Live site, 2026-11-16: `/game/{1,1000,1008}`, `/play/daily` with various query strings, `/play/daily/1000`, `/archive`, `/play/archive`, `/history`, `/sitemap.xml`, `/api/games`, `/game/daily`, `/game/practice`, `/faq`, `/instructions`.
- Server functions (IDs as served 2026-11-16; they change on redeploy):
  - `linxicon-game`: `621304c9…c739c4d`
  - `submit-linxicon-daily-word`: `9c16d318…34fef`
- Calls to these functions need an `Origin: https://linxicon.com` header. Without it, the server answers `403 Invalid request` [observed]. That detail is missing from the automation findings.
- Bundles: `_gameid_-BfjMojAp.js` (route reads only `authRecoveryPreview` from the query string), `gameLoader-CEak9TAu.js` (loader call `{gameId: mode==="practice"?"practice":"daily", search}`; daily-submit schema with `gameNumber: int().positive()`).
- Wayback Machine: CDX for `linxicon.com/play/daily`. Snapshots `20261010080202` and `20261011111237` (`id_` raw).
- Web search for a Linxicon archive or past puzzles: no relevant results.
