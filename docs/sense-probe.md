# Sense probe: can a prompt find a rare-sense bridge?

**Question.** On Daily #1016 (bind → analyze), (P) and (N-list) won in 1 Placement with "check". The game scored check 0.6 to both sides, through WordNet: bind.n.01 ("something that hinders as if with bonds") is a kind of hindrance.n.01, one of whose lemmas is *check*, and analyze.v.01 and check.v.01 ("examine so as to determine accuracy…") are hypernym and hyponym. No Haiku Player proposed "check" on turn 1. c-daily placed it on turn 10. c-practice-daily proposed it on 4 turns but rated bind–check at 0.05–0.10 itself, never placed it, and needed 43 Placements. Can a prompt get Haiku to propose it, or Jev to score it high?

**Answer: no.** No prompt got Haiku to propose "check" in 80 samples. The only Jev question that lifts bind–check above 0.5 lifts the non-Links more, and its AUC falls. Terms follow `CONTEXT.md`.

## Method

`runs/sense-analysis/probe.py` (not tracked, like the other analysis scripts) runs offline on the turn-1 Board for bind → analyze, with no game calls. Run `sense-probe-20261124T142732Z` cost $0.022 on the trial ledger. Labels come from the local scorer: p ≥ 0.5 counts as a Link (`docs/local-scorer.md`).

- **Haiku:** generator (J)'s prompt (`agent/prompts.py`), 20 samples per arm. The arms change only the instruction, and H1 and H2 also add a required field ahead of `candidates`:
  - **H0:** the Roster prompt.
  - **H1 senses:** list at least 4 senses of each Anchor word (noun and verb, uncommon ones too) first. Then propose Candidates that relate to some sense of each word.
  - **H2 categories:** list what each Anchor word is a kind of, in any sense. Then bridge through a shared category.
  - **H3 substitutes:** propose words that could replace the start word in one sentence and the target word in another.
- **Jev:** 15 labelled words against each Anchor word, under five questions:
  - `strong` (the Roster's question)
  - `game`
  - `thesaurus`: would a thesaurus list one word under some entry of the other?
  - `senses`: `strong`, with Haiku's sense list for the board word added to the state
  - per-sense max: `strong` asked once per sense, taking the max

## Results

### Haiku

| Arm | Proposed "check" | Candidates the local scorer expects to Link both sides |
|---|---|---|
| H0 Roster prompt | 0/20 | 0/200 |
| H1 senses | 0/20 | 0/200 |
| H2 categories | 0/20 | 0/200 |
| H3 substitutes | 0/20 | 0/200 |

- **The arms change the words, not their shape.** H0 proposes tie, fasten, examine and dissect. H1 adds parse, binder, assay, constrain and tether, and H2 adds bandage, restrain and oblige. Every Candidate still fits one side only.
- **Writing out the senses isn't enough.** In H1, Haiku listed bind as "constrain or obligate" and "a difficult situation", then proposed *constrain* and *restrain*, which are synonyms of *check*. It never turned to a word that also fits *analyze*.
- H3 came closest, with *fix*, *hold* and *test*, but it never proposed "check".

### Jev

| Question | bind–check | AUC, bind words | analyze–check | AUC, analyze words |
|---|---|---|---|---|
| strong (Roster) | 0.23 | 0.90 | 0.74 | 1.00 |
| game | 0.38 | 0.90 | 0.89 | 1.00 |
| thesaurus | 0.26 | 0.90 | 0.80 | 1.00 |
| senses in the state | 0.28 | 0.85 | 0.61 | 0.99 |
| per-sense max | **0.53** | 0.84 | 0.77 | 0.97 |

- **Only per-sense max lifts bind–check above 0.5, and it lifts the non-Links more:** predicament 0.96, jam 0.79, book 0.75. "Count this sense" makes Jev more generous across the board, not better at telling which words Link.
- **Jev scores by meaning:** under `strong`, curb and hamper score 0.77 and 0.74 against bind but don't Link, and check (their synonym) scores 0.23 but does. The game's edge exists only because of how WordNet files bind.n.01, and a meaning judgment has no way to recover that.
- The analyze side is easy under every question (AUC 0.97–1.00). The rare sense on the bind side is the hard part.

## Takeaway

This result fits with the generic-verb Nudge and the Jev game question (`docs/generic-verb-probe.md`, `docs/jev-game-question.md`). A bridge that comes from WordNet's sense structure can't be prompted out of Haiku or worded into Jev. The local scorer finds it because it reads WordNet directly. That supports the report's framing: the gap is access to the game's scoring function, not reasoning about meaning.

**Caveat:** this is one pair, so it is an illustration, not a measurement. A fuller version would repeat the probe on Dailies and model-2x2 pairs where (P) found a 1-Placement bridge.
