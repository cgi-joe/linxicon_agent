# Pool-size probe: does a bigger Candidate pool steady (J)'s pick?

**Question.** The J players' results are spread about as widely as one player replaying the same pair. On the same opening Board, 8 J players placed 4.8 different words on average. If each turn's 10 Candidates are a noisy sample of what Haiku could propose, a bigger pool `k` should make the best-V word more stable, and the Games less noisy.

**Answer: no.** A bigger pool makes the pick *less* stable, and the words picked from it Link *less* often, even though Jev rates them higher. We didn't play Games at a bigger k (the planned Stage B), because this probe predicts it would hurt.

## Findings

Run `runs/trials/pool-probe/20261123T171648Z`:
- **Boards:** 28 frozen Practice-train (J) Boards, 20 openings and 8 mid-Game.
- **Turns:** single KB-off (J) turns at k = 10, 20, 40 and 80, 6 reps each, so 672 turns, with nothing placed.
- **Scoring:** every pick scored against the real Pair Scores on linxicon.com (`--oracle`).
- **Cost:** $1.34.

| k | Modal-pick share | Distinct picks per Board | Distinct Candidates over 6 reps | Last rep's new share | Jev's P_S·P_T of the pick | Links to any Side word | Links to both Sides | $ per turn |
|---|---|---|---|---|---|---|---|---|
| 10 | 0.50 | 3.7 | 32 | 0.14 | 0.20 | **0.69** | 0.036 | 0.0008 |
| 20 | 0.40 | 4.5 | 56 | 0.13 | 0.30 | 0.56 | 0.042 | 0.0011 |
| 40 | 0.38 | 4.6 | 110 | 0.17 | 0.29 | 0.54 | 0.048 | 0.0021 |
| 80 | 0.31 | 5.0 | 238 | 0.21 | 0.28 | 0.54 | 0.024 | 0.0040 |

1. **The pick gets less stable as k grows.** The modal pick falls from half the reps to under a third, on openings and mid-Game Boards alike (`summary-opening.csv`, `summary-mid.csv`).
2. **Haiku's pool doesn't saturate.** At k = 80 the sixth rep still adds 21% new words, so there is no fixed pool for the argmax to settle on.
3. **Bigger pools mean more near-ties at the top of V.** At k = 80 an average of 12 Candidates are within 0.05 of the best V, and the gap between the top two shrinks from 0.13 to 0.10. The calibration map is isotonic (flat steps), so many raw p values map to the same calibrated p. Ties then follow the LLM's list order, which is random.
4. **The winner's curse, measured.**
   - Going from 10 to 20 Candidates raises Jev's predicted P_S·P_T of the pick from 0.20 to 0.30, and it stays there after that.
   - The real two-Side rate stays at 2–5%.
   - The share of picks that Link at all falls from 0.69 to about 0.54 (115/168 against 90/168).
   - So the max of a bigger pool is a word that looks better to Jev and is worse.

### Caveats
- Single turns, not Games. A pick's value also depends on what it sets up, which the probe doesn't see.
- Picks on the same Board aren't independent, so the 0.69 vs 0.54 gap is weaker evidence than a two-proportion test on 168 picks would suggest.
- The mid-Game Boards are capped at 12 Side words, to bound Jev's cost.
- **Aborted first run.** `20261123T171110Z` (marked `ABORTED`, $0.23) refused Haiku's overlong batches: asked for 80, it returns 81–90. The fix keeps the first k.

## Design
- **The setting.** `k` is an opt-in Player setting (2–100; for b, c and J). A Roster Player without it sends byte-identical prompts and writes identical Traces. With it:
  - the prompt and the output schema ask for k Candidates
  - a batch of at least k keeps its first k
  - `max_tokens` is max(2048, 40k)
- **The probe.** `uv run pool-probe` (runbook, "Pool-size probe"):
  - Boards come from Practice-train only, never Practice-eval.
  - Each turn uses a fresh Agent and `Agent.choose`, regeneration included.
  - Reps are the outer loop, so a capped run stays balanced across k.
  - Spend goes on the trial ledger as `pool-probe-k<k>`.

## What it suggests
The scatter between J players comes from taking the argmax over a miscalibrated score with many ties, not from sampling too few Candidates. Cheap follow-ups, each testable with this probe:
- **Ties:** break them on raw Jev p instead of list order.
- **Calibration:** refit the map on two-Side outcomes rather than single Links.
- **Consensus:** place the word that wins most often across several resampled batches instead of one argmax.
