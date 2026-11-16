# Which LLM on OpenRouter, and what will the experiment cost?

Resolves [#5](https://github.com/cgi-joe/linxicon_agent/issues/5). Researched 2026-11-16. Prices change, so re-pull them before the run.

## Answer

- **Use `anthropic/claude-haiku-5.5` as the Candidate generator, with reasoning off.** It costs $0.10 per million input tokens and $0.50 per million output tokens, and it supports structured outputs.
- **Expected spend is about $12, or about $23 with a 2× safety margin.** That fits the ~$25 target if games average about 20 turns. If every game runs to #2's 48-Placement cap, the total is about $27 (see the sensitivity table). The estimate covers 10 agent Players × 19 Daily Games, plus 300 Demo Games played by each of generators (c) and (J).
- **Demo Games account for about 80% of the cost.** If spend runs over, cut the number of Demo Games first. The second option is to have (c) and (J) share one demo KB, so only one generator plays Demo Games. The third is to keep reasoning off and the prompt short.
- **Jev costs very little**: $0.042 per million input tokens, about $0.011 per (J) game, and about $4 in total even under conservative assumptions.
- **Avoid larger models.** Claude Sonnet 5.5 would cost about $150 before any margin.

## Sources

All prices come from OpenRouter's public API. Both endpoints are free and need no key.

- Model list: `GET https://openrouter.ai/api/v1/models` (469 models on 2026-11-16). For each model it gives the `pricing` (USD per token) and the `supported_parameters` it accepts.
- Per-provider endpoints: `GET https://openrouter.ai/api/v1/models/<id>/endpoints`. These show the price, structured-output support and uptime for each provider.
- Jev: `GET https://openrouter.ai/api/v1/models/typesafe/jev-1.13/endpoints` returns `"pricing":{"prompt":"0.000000042","completion":"0"}` from provider TypeSafe, with a 262,144-token context. That matches the jev skill's note that Jev is billed per input token only. The decisions endpoint is `POST https://openrouter.ai/api/alpha/decisions`.
- TypeSafe docs ([responses](https://docs.typesafe.ai/sdk/python/api/types/responses.md)): every response carries `usage.input_tokens`. The docs do **not** say whether a multi-question request bills the state once or once per question, so the estimate below assumes the more expensive case.

## Shortlist

All four models list both `structured_outputs` and `response_format` in `supported_parameters`. Prices are OpenRouter's headline prices in USD per million tokens.

| Model | Input | Output | Context | Notes |
| --- | --- | --- | --- | --- |
| **`anthropic/claude-haiku-5.5`** (recommended) | 0.10 | 0.50 | 1M | Anthropic's newest small model (snapshot 20261007). The price rises to $0.50 / $2.50 above 100k prompt tokens, which this project won't reach. The Bedrock and "Claude Platform on AWS" endpoints do **not** list `structured_outputs`. |
| `openai/gpt-5.6-luna` (alternative) | 0.20 | 1.20 | 1.05M | OpenAI's fast, low-cost GPT-5.6 tier. Supports `seed`, which helps reproducibility. One OpenAI endpoint lists $0.10 / $0.60, but the default route should not be assumed to use it. |
| `google/gemini-3.1-flash-lite` (alternative) | 0.25 | 1.50 | 1M | Google's low-cost tier. Supports `temperature` and `seed`. Reasoning tokens are billed as `internal_reasoning` at the output price. |
| `anthropic/claude-sonnet-5.5` (upper bound) | 2.00 | 10.00 | 1M | Over budget for the full run. Use it only for a small spot check if the stronger model is ever in question. |
| `typesafe/jev-1.13` (scorer) | 0.042 | 0 | 262k | Billed per input token only. |

Cheaper options exist, such as `openai/gpt-5-nano` at $0.05 / $0.40 and `google/gemini-2.5-flash-lite` at $0.10 / $0.40. They are older or smaller models, and Haiku 5.5 already fits the budget at a similar price, so they are not recommended.

Every shortlisted model is a reasoning model (`reasoning` / `reasoning_effort` is supported), and OpenRouter bills reasoning tokens as output. **Set reasoning off or to minimal**: 1,000 reasoning tokens per call roughly doubles the bill (see the sensitivity table).

The `:batch` variants cost half as much, but they are asynchronous, so they don't suit a live, turn-by-turn game loop.

Two practical notes:

- Send `provider: {"require_parameters": true}` so OpenRouter never routes a structured-output request to an endpoint that can't honour it, such as Haiku's Bedrock endpoint.
- **No quality benchmark for word association was found in primary sources.** The capability ranking above is the vendors' own positioning. A short pilot on Demo Games (below) is the real test.

## Cost estimate

### Assumptions

| Quantity | Value | Why |
| --- | --- | --- |
| Turns per game | 20 | Given in #5 |
| Daily Games | 19 | Given in #5 |
| Agent Players per Daily Game | 10 | 11 Players minus the human, who costs nothing |
| Demo Games | 300 per generator, for (c) and (J), so 600 agent-games | "A few hundred". Assumes each generator fills its own demo KB |
| LLM calls per turn, (a) and (b) | 1 | No threshold |
| LLM calls per turn, (c) and (J) | 1.3 | Threshold rule: 30% of turns regenerate once |
| LLM input tokens per call | (a) 1,000; (b) 1,200; (c) and (J) 1,500 | System prompt plus Game Memory (chain and rejected words) |
| Extra input when a KB is in the prompt | +1,000 | Daily-learned, Demo-frozen and Demo + Daily conditions, and all Demo Games |
| LLM output tokens per call | (a) 20; (b) 150; (c) 250; (J) 200 | JSON with 1 or 10 words, plus confidences for (c) |
| KB update call at game end | 3,000 in / 500 out | Learning conditions (Daily-learned, Demo + Daily) and all Demo Games |
| Jev input tokens per (J) turn | 10 × (800 + 200) = 10,000 | One score question per Candidate. Conservatively assumes the 800-token state is billed again for each question |
| Jev requests per (J) turn | 1.3 | Regeneration means the new Candidates get scored too |
| Reasoning tokens | 0 (sensitivity case: 1,000 per call) | Reasoning off |

### Arithmetic, worked for Haiku 5.5 ($0.10 / $0.50 per million)

The cost of one LLM call is `(in × 0.10 + out × 0.50) / 1e6`. One game is 20 turns × calls per turn, plus the KB update where that applies.

| Player | Per game |
| --- | --- |
| (a) | 20 × (1,000×0.10 + 20×0.50)/1e6 = **$0.0022** |
| (b) | 20 × (1,200×0.10 + 150×0.50)/1e6 = **$0.0039** |
| (c), KB off | 20 × 1.3 × (1,500×0.10 + 250×0.50)/1e6 = 26 × 275e-6 = **$0.00715** |
| (c), KB in prompt | 26 × (2,500×0.10 + 250×0.50)/1e6 = 26 × 375e-6 = **$0.00975**, plus a KB update (3,000×0.10 + 500×0.50)/1e6 = $0.00055 in learning conditions |
| (J), LLM part | 26 × (1,500×0.10 + 200×0.50)/1e6 = **$0.0065** with KB off; 26 × 350e-6 = **$0.0091** with a KB, plus $0.00055 when learning |
| (J), Jev part | 26 × 10,000 × 0.042e-6 = **$0.0109** |

| Item | Haiku 5.5 |
| --- | --- |
| One Daily Game, all 10 agent Players | $0.122 |
| × 19 Daily Games | **$2.32** |
| Demo Games: 300 × [(c) $0.0103 + (J) $0.0206] | **$9.26** |
| **Total** | **$11.58** |
| With a 2× margin (dev/debug runs, retries, longer prompts than assumed) | **$23.16** |

Jev's share of the total is ($0.0109 × (4×19 + 300)) ≈ **$4.11**. It does not depend on which LLM is chosen.

### All models

From [`openrouter-cost-calc.py`](openrouter-cost-calc.py), which uses the same assumptions:

| Model | Daily ×19 | Demo 300×2 | Total | ×2 margin | Total with 1k reasoning tokens per call |
| --- | --- | --- | --- | --- | --- |
| **Claude Haiku 5.5** | $2.32 | $9.26 | **$11.58** | $23.16 | $22.08 |
| GPT-5.6 Luna | $4.01 | $16.01 | $20.02 | $40.04 | $45.20 |
| Gemini 3.1 Flash Lite | $4.81 | $19.19 | $24.00 | $48.00 | $55.48 |
| Claude Sonnet 5.5 | $30.66 | $122.98 | $153.64 | $307.27 | $363.52 |

All totals include Jev's ~$4.11.

### Does it fit ~$25?

**Yes, with Haiku 5.5 and reasoning off**: $11.58 expected, about $23 in the pessimistic case. The other two cheap models fit only if every assumption holds, with no margin left.

### Sensitivity to game length

The 20-turn figure comes from #5. [#2](https://github.com/cgi-joe/linxicon_agent/issues/2) found that a game can run to **48 Placements**, and an unsolved game uses all of them. Cost grows almost linearly with turns:

| Average turns per game | Haiku 5.5 total | ×2 margin |
| --- | --- | --- |
| 20 | $11.58 | $23.16 |
| 30 | $17.19 | $34.38 |
| 48 (every game hits the cap) | $27.28 | $54.55 |

If the agents solve slowly, Haiku with about 300 Demo Games per generator goes over budget. Cap Demo Games at a lower Placement Budget, or play fewer of them; see knob 1. Daily Games alone cost at most $5.51 even at 48 turns.

### Knobs to turn if over budget, in order

1. **Number of Demo Games.** They make up about 80% of the spend, and each 100 Demo Games per generator costs about $3.10 with Haiku. Daily Games are the scarce test set, so never cut those.
2. **Share one demo KB between (c) and (J)**, so only one generator plays Demo Games. This roughly halves the demo cost. It overlaps the open question "Demo-frozen KB construction" on #1.
3. **Reasoning off and short prompts.** Reasoning tokens are the biggest unknown multiplier. Cap the KB snippet in the prompt as well.
4. **Jev state size.** Send one request with only the chain, the target and the Candidates in the state. This matters only if Jev bills the state once per question.

### Verify early

Run 5 Demo Games with each of (c) and (J) on Haiku 5.5, then read `usage` from the OpenRouter responses and Jev's `usage.input_tokens`. Replace the assumed token counts in `openrouter-cost-calc.py` with the measured ones and rerun it. This costs a few cents and settles both the token assumptions and the open question of how Jev bills multi-question requests.
