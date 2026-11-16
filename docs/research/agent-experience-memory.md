# How do LLM agents store and reuse experience across episodes?

Research for [#4](https://github.com/cgi-joe/linxicon_agent/issues/4). It feeds the **Knowledge Base** design (what a Player keeps across games; see `CONTEXT.md`) and doubles as related work for the report. **Game Memory**, what a Player knows within one game, is out of scope here.

All claims come from the papers' own arXiv pages (abstract plus full-text HTML). Some details were read from a summary of the later sections rather than verbatim text; those are marked *(summary)* and should be re-checked before quoting them in the report.

## TL;DR

- Cross-episode memory in LLM agents comes in three cheap shapes. None of them needs training:
  1. A **distilled insight list** or "playbook" of natural-language rules, placed in the prompt in full (ExpeL insights, CLIN, Dynamic Cheatsheet-Cu, ACE).
  2. **Retrieved past episodes** used as few-shot exemplars. These are fetched by embedding similarity between the new task and old tasks (ExpeL trajectories, Synapse, Dynamic Cheatsheet-RS).
  3. A **library of verified sub-solutions**, keyed by an embedded description (Voyager skills, Agent Workflow Memory).
- Reflexion is the ancestor of these, but its memory covers retries of the *same* task. Linxicon games don't repeat, so it fits Game Memory better than the Knowledge Base.
- The failure modes the papers report are consistent:
  - Bad reflections or insights poison the memory (ExpeL, DC, ACE).
  - Rewriting the whole memory each step makes it collapse (ACE).
  - Rewrites drift toward short, generic advice (ACE's "brevity bias").
  - Retrieved examples can confuse the model (DC).
  - Weak models gain little, because they write bad memories (DC, ACE).
- **Recommendation for a ~2-week build:** an ACE/ExpeL-style **insight playbook** (bullets with helpful/harmful counters, updated by deltas rather than rewrites, all of it in the prompt), plus a **past-game exemplar store** retrieved by embedding the start and target words. A Voyager-style **bridge library** of verified accepted links is an optional third piece that fits Linxicon's feedback well. Searches turned up no published work on cross-game memory for word or semantic-search games, so this would be a genuine (small) contribution.

## The designs

### Reflexion (Shinn et al., 2023): [arXiv:2303.11366](https://arxiv.org/abs/2303.11366)

- **Stores:** verbal self-reflections on task feedback in an "episodic memory buffer." The model's weights are not updated.
- **Retrieves:** the whole buffer goes into the prompt. It is capped at Ω stored experiences, "usually set to 1-3," because of context limits (Sec. 3). The cap was 3 on ALFWorld and HotpotQA and 1 on programming.
- **Updates:** after each failed trial, the agent writes a reflection and appends it, keeping only the last Ω.
- **Scope:** the loop retries the *same* task (e.g. HotpotQA retries "on failed tasks until it produced 3 consecutive failed attempts," Sec. 4.2). It is intra-task, not cross-task.
- **Failure modes:**
  - On WebShop it showed no improvement after four trials, and its reflections were not helpful *(summary, App. B.1)*. That is a task needing diverse exploration, much like guessing words.
  - It can get stuck in local minima *(summary, Sec. 5)*.
  - It depends on reliable self-evaluation: the false-positive rate of its own tests was 16.3% on MBPP Python.
- **Linxicon fit:** this is a Game Memory technique (e.g. "why was my last Placement rejected?"). As a Knowledge Base it only fits if a game is replayed.

### ExpeL (Zhao et al., 2023, AAAI-24): [arXiv:2308.10144](https://arxiv.org/abs/2308.10144)

- **Stores:** two things:
  - an **experience pool** of successful trajectories, gathered on training tasks;
  - a list of **natural-language insights**, extracted by comparing successful and failed trajectories, and by looking across sets of successes.
- **Retrieves:**
  - Trajectories go into a Faiss vector store and are embedded with `all-mpnet-base-v2`. The top-k most similar *tasks* (by inner product) are fetched as few-shot demos (Sec. 4.2). Per-benchmark k was small, 2-6 *(summary, App. E)*.
  - Insights: "the full list of extracted insights" is concatenated into the prompt (Sec. 4.3). The authors note that "as the list of extracted insights grows, retrieval could be a feasible solution."
- **Updates:** the LLM edits the insight list with **ADD / EDIT / UPVOTE / DOWNVOTE** operations.
  - A new insight starts with an importance count of 2; UPVOTE and EDIT add 1, and DOWNVOTE subtracts 1.
  - An insight is removed when its count reaches 0. This is meant to protect against suboptimal successes (Sec. 4.2).
  - Learning happens in a separate training phase, then the memory is frozen for evaluation.
- **Failure modes:** reflections sometimes hallucinate, which misleads insight extraction *(summary, Sec. 6)*.
- **Linxicon fit:** this matches the **Demo-frozen** condition almost exactly: gather on Demo Games, extract insights and successful chains, freeze, then test on Daily Games.

### Voyager (Wang et al., 2023): [arXiv:2305.16291](https://arxiv.org/abs/2305.16291)

- **Stores:** an "ever-growing skill library" of executable code. Only programs that pass self-verification get added.
- **Retrieves:**
  - Each entry is keyed by the embedding of its program description, which GPT-3.5 generates. The embedding model is `text-embedding-ada-002` (Sec. 3.1).
  - The query is the embedding of the current task plan plus environment feedback, and the top-5 skills are returned (Fig. 4).
- **Updates:** a skill is appended after it passes environment feedback, execution errors, and self-verification.
- **Failure modes:** API cost, the agent getting stuck without producing a correct skill, and a curriculum that proposes unachievable tasks *(summary, Sec. 4)*.
- **Linxicon fit:** the useful idea is to **store only what the environment verified**. The Linxicon analogue of a "skill" is an *accepted link* (word A was accepted next to word B), or a "hub" word that bridged many pairs. These are cheap to key by the word itself, with no embedding needed.

### Agent Workflow Memory (Wang et al., 2024): [arXiv:2409.07429](https://arxiv.org/abs/2409.07429)

- **Stores:** "workflows," meaning reusable routines induced from past trajectories.
- **Updates:** workflows are induced offline from training examples or online from test queries.
- **Results:** relative success gains of +24.6% on Mind2Web and +51.1% on WebArena. Online AWM's lead grows as the train/test gap widens.
- **Linxicon fit:** the online induction maps to **Daily-learned** (learning from the test stream). A Linxicon "workflow" would be a procedure like "find a category word shared by both ends, then specialise." This overlaps heavily with the insight playbook.

### CLIN (Majumder et al., 2023): [arXiv:2310.10134](https://arxiv.org/abs/2310.10134)

- **Stores:** a textual memory of *causal abstractions* ("X is necessary for Y") rather than general hints.
- **Updates:** after every trial.
- **Results:** beat Reflexion by 23 absolute points on ScienceWorld, and transferred to new environments and tasks (+4 and +13 zero-shot, more with continued updates).
- **Linxicon fit:** this supports phrasing playbook entries as checkable causal claims, e.g. "abstract nouns rarely link to concrete targets."

### Dynamic Cheatsheet (Suzgun et al., 2025): [arXiv:2504.07952](https://arxiv.org/abs/2504.07952)

- **Stores:** a self-curated cheatsheet of concise strategies, code snippets, and insights. It does not store full transcripts.
- **Variants:**
  - **DC-Cu** has no retrieval: the whole cheatsheet goes into the prompt and is curated after each answer.
  - **DC-RS** retrieves the top-3 past input/output pairs by cosine similarity (`text-embedding-3-small`) before curating and answering.
- **Updates:** at test time, with no ground-truth labels.
- **Results:** GPT-4o went from 10% to 99% on Game of 24, and Claude 3.5 Sonnet's AIME accuracy more than doubled.
- **Failure modes (explicit):**
  - "DC is not a panacea." Small models (GPT-4o-mini) gain little because they fill memory with flawed strategies.
  - "Retrieval can, in some cases, introduce confusion" (GPT-4o on GPQA).
  - Faulty heuristics get amplified *(summary)*.
  - Some memory updates truncate content ("Previous content […] preserved") *(summary)*.
  - Gains are not uniform: Claude only went from 12% to 14% on Game of 24 under DC-RS.

### ACE: Agentic Context Engineering (Zhang et al., 2025, ICLR 2026): [arXiv:2510.04618](https://arxiv.org/abs/2510.04618)

- **Stores:** an "evolving playbook" of bullets. Each bullet has a **unique ID, counters for how often it was marked helpful or harmful**, and short content: a strategy, domain concept, or common failure mode (Sec. 3.1).
- **Updates:** a Generator → Reflector → Curator loop. The Curator emits *delta* bullets, which are merged by "lightweight, non-LLM logic."
  - Existing bullets are updated in place (counters incremented).
  - Embedding-based de-duplication prunes redundancy, either proactively or lazily when the context fills up (Sec. 3.2).
- **Named failure modes of naive approaches (Sec. 2.2):**
  - **Context collapse:** when an LLM rewrites the whole memory each step, the context dropped from 18,282 tokens to 122 tokens in one step, and accuracy fell from 66.7 to 57.1, *below* the 63.7 no-memory baseline.
  - **Brevity bias:** optimisation drifts toward short, generic instructions.
  - Removing incremental updates hurt substantially on AppWorld *(summary, App. A.5)*.
- **ACE's own limits:** it needs a reasonably strong Reflector. Noisy reflections can make the playbook harmful *(summary, Sec. 5)*.
- **Linxicon fit:** this is the most directly copyable update rule. Its helpful/harmful counters line up with outcome signals we get for free: whether a Placement was accepted, and whether the game was solved within the Placement Budget.

### Synapse (Zheng et al., 2023, ICLR 2024): [arXiv:2306.07863](https://arxiv.org/abs/2306.07863)

- **Stores:** full trajectories as exemplars, with states abstracted to save context.
- **Retrieves:** by embedding similarity of the task, against an "exemplar memory."
- **Results:** 99.2% on MiniWoB++.
- **Linxicon fit:** supports keeping exemplars *compact*. A past game reduces to start, target, the accepted chain, and the rejected words, which is a few dozen tokens.

## What this means for the Linxicon Knowledge Base

The 2-3 most applicable designs, in order of cost:

| Design | Stores | Retrieves | Updates | Main risk |
|---|---|---|---|---|
| **A. Insight playbook** (ExpeL insights + ACE bullets) | ≤ ~50 short bullets about bridging strategy, each with an id and helpful/harmful counters | All of it, in the LLM's Candidate-generation prompt | After each game, the LLM proposes ADD/EDIT/UPVOTE/DOWNVOTE deltas; code applies them; delete at count 0; never rewrite the whole list | Poisoned or generic bullets; collapse if rewritten |
| **B. Past-game exemplars** (ExpeL trajectories / Synapse / DC-RS) | One compact record per game: start, target, accepted Chain, rejected Placements, solved? | Top-k (k≈2-3) by embedding similarity of "start → target" (any small sentence embedder) | Append after each game; optionally keep only solved games | Irrelevant neighbours confusing the model (DC) |
| **C. Bridge library** (Voyager-style verified store) | Accepted links (word pairs the game accepted) and hub words that bridged many games | Exact-word lookup on the current start and target words and the Chain so far; also usable as a prior for Jev | Append only environment-verified links | Sparse hits on new vocabulary; over-reliance on familiar hubs |

Mapping to the experimental conditions:

- **off:** none of A, B, or C.
- **Demo-frozen:** build A, B, and C from Demo Games, then freeze them, as ExpeL does.
- **Daily-learned:** update online from Daily Games only, as in DC and online AWM. It is strictly causal: a Daily Game may only use knowledge from *earlier* days, otherwise the shared test set leaks.
- **Demo + Daily:** start from the Demo-frozen state and keep updating on Daily Games.

Practical notes drawn from the failure modes:

1. **Update by deltas, never by full rewrites** (ACE context collapse). Keep the playbook in a JSON file and have code apply the operations.
2. **Gate what enters memory on environment signals, not self-judgement:** whether a Placement was accepted, and whether the game was solved. Reflexion and ExpeL both report self-evaluation errors and hallucinated reflections. Voyager only stores verified skills.
3. **Cap the size and keep the whole thing in the prompt.** At this scale (tens of games) ExpeL's and DC-Cu's "everything in context" is simpler than retrieval. Add retrieval only for B.
4. **Use a strong model for the reflect/curate step**, even if Candidate generation uses a cheap one. DC and ACE both find that weak models write harmful memories.
5. **Log the Knowledge Base version per game**, so ablations can attribute changes to it.

## Evidence for word / semantic-search tasks

There is no direct evidence. A search for LLM agents with cross-game memory on Semantle, Codenames, or word-association games found benchmarks that evaluate single games without persistent memory, for example [Codenames as a Benchmark for LLMs, arXiv:2412.11373](https://arxiv.org/abs/2412.11373) and [Hakimov et al., arXiv:2502.11707](https://arxiv.org/abs/2502.11707). The closest analogue is Dynamic Cheatsheet's Game of 24, a combinatorial puzzle with discoverable reusable strategies, where a cheatsheet took GPT-4o from 10% to 99%. Reflexion's WebShop result (no improvement on a search-like task) is the cautionary counterpart. Whether a Linxicon Knowledge Base helps is therefore an open empirical question, which is what the conditions above test.

## Sources

- Shinn et al., *Reflexion: Language Agents with Verbal Reinforcement Learning*, [arXiv:2303.11366](https://arxiv.org/abs/2303.11366)
- Zhao et al., *ExpeL: LLM Agents Are Experiential Learners*, [arXiv:2308.10144](https://arxiv.org/abs/2308.10144)
- Wang et al., *Voyager: An Open-Ended Embodied Agent with Large Language Models*, [arXiv:2305.16291](https://arxiv.org/abs/2305.16291)
- Wang et al., *Agent Workflow Memory*, [arXiv:2409.07429](https://arxiv.org/abs/2409.07429)
- Majumder et al., *CLIN: A Continually Learning Language Agent*, [arXiv:2310.10134](https://arxiv.org/abs/2310.10134)
- Suzgun et al., *Dynamic Cheatsheet: Test-Time Learning with Adaptive Memory*, [arXiv:2504.07952](https://arxiv.org/abs/2504.07952)
- Zhang et al., *Agentic Context Engineering*, [arXiv:2510.04618](https://arxiv.org/abs/2510.04618)
- Zheng et al., *Synapse: Trajectory-as-Exemplar Prompting with Memory for Computer Control*, [arXiv:2306.07863](https://arxiv.org/abs/2306.07863)
- Stephenson et al., *Codenames as a Benchmark for Large Language Models*, [arXiv:2412.11373](https://arxiv.org/abs/2412.11373)
- Hakimov et al., [arXiv:2502.11707](https://arxiv.org/abs/2502.11707)
