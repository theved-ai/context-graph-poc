# Context Graph Research — OSS Substrate

This folder captures the research and scoping work done before starting any implementation. The goal was to determine **which OSS-workflow use case (if any) genuinely needs a Context Graph (CG) as a solution** — as opposed to being solvable by an LLM, RAG, or vector DB.

## Read order

1. **`01_context_graph_concept.md`** — What a Context Graph is, the problem it solves, its layers, math foundations (Bayes vs the kernel-density / marginalization form Akoratana uses), and real-world applications. Also distinguishes the two value propositions hiding inside the CG concept.

2. **`02_eligibility_framework.md`** — The six prerequisites a use case must satisfy for CG to be the right tool. For each prerequisite, why it matters and how it ties back to what CG actually is. The decisive "when to drop CG and use something simpler" test.

3. **`03_oss_use_case_audit.md`** — Every candidate OSS use case run through the eligibility framework, with side-by-side comparison to LLM-alone / RAG / vector-DB alternatives. Verdicts for ~18 candidate decisions. Final selected use case plus full justification.

## Source material

- [Akoratana — "Context Graph"](https://www.akoratana.com/posts/context-graph) — the "decision traces, not data" framing; structural-equivalence and walks; world-model framing.
- [Foundation Capital — "Context Graphs: AI's Trillion-Dollar Opportunity"](https://foundationcapital.com/ideas/context-graphs-ais-trillion-dollar-opportunity) — the market-level framing; example companies (PlayerZero, Maximor, Regie, Arize); decision-trace emission at execution time vs ETL.

These are treated as the source of truth for what a Context Graph is and what it claims to solve.

## Substrate

OSS GitHub repository activity, specifically [`langchain-ai/langgraph`](https://github.com/langchain-ai/langgraph), was chosen as the PoC substrate. Rationale and scale numbers (1,575 issues, 4,998 PRs, 55 labels, 100+ contributors) are in `03_oss_use_case_audit.md`.

## Core definitions in one place

For quick reference — the operational definitions the research converged on:

**Decision trace:** a trajectory in which all three of (input state, action taken + its reasoning, observed outcome) are captured. A CG can only be constructed over a corpus of decision traces. Pure state-transition logs without reasoning yield an activity log, not a CG-trainable corpus.

**Activity log vs decision trace:** logs record what happened; traces additionally record why. The "why" can be explicit (text rationale) or implicit (the action itself encodes a judgment — e.g., who reviewed encodes who had expertise + authority). Without one form of the why, CG training produces spurious correlations.

**Why CG matters for systems-of-record:** state transitions in SoR software (Salesforce, Workday, SAP, GitHub) are gated on human operators specifically because the reasoning has never been captured. Turning activity logs into decision traces is what dissolves the gate — software can then propose, then autonomously perform, transitions with full audit trail.

**Stochastic vs Markov vs non-Markov:** "stochastic" and "probabilistic" are synonyms meaning "involves randomness." The relevant subclassification *within* stochastic processes is by memory: Markov = outcome depends only on current state + action; non-Markov = outcome depends on accumulated history beyond current state. **CG's domain is the non-Markov subclass** — it is fundamentally a tool for non-Markov stochastic decision processes.

**CG = learned sufficient statistic of history:** a non-Markov process can be made approximately Markov by enriching the state with a history-summary. CG's structural embedding *is* that summary, learned automatically from the trajectory corpus rather than designed by hand. This is the precise mathematical specification of what CG does.

**The hand-engineerability test:** even within non-Markov stochastic systems, CG is the right tool only when the relevant history-summary is **not** hand-engineerable — specifically when the right "feature" is a high-dim joint distribution across typed entities, a structural/relational pattern, or a multi-entity comparison that combinatorially blows up if enumerated by hand. If a domain expert could write the right feature set as a few SQL queries, use a classifier. If not — CG.

**CG-eligible workflow (one-line filter):** a workflow is CG-eligible if and only if it involves repeated state transitions whose outcome depends non-Markovianly on prior trajectories across one or more systems, the reasoning driving those transitions is captured (explicitly or implicitly) in the data substrate, AND the required history-summary is not tractably hand-engineerable.

**Fundamental limit:** a CG can only predict outcomes observed in the training corpus. Full autonomy is impossible because real systems evolve — new outcome classes emerge that the CG has never seen. The honest deployment pattern is hybrid: CG handles known outcome space; humans handle novelty and feed new trajectories back as training data.

## Bottom-line conclusion of the research

After auditing ~18 candidate OSS workflow decisions against the six prerequisites, **a single use case survived all filters as a defensible CG-only solution**:

> **Community-member mention / engagement routing** — *"For this new issue or PR, which community member should be mentioned to move it forward, based on accumulated implicit-expertise signals from past engagement patterns?"*

It is the only OSS workflow decision that simultaneously:
- Is repeated frequently enough to train embeddings (~thousands of mention events)
- Has all of (input, reasoning, outcome) captured in GitHub data — reasoning being implicitly encoded in the *pattern* of past engagements
- Depends on a joint distribution across multiple typed entities (community-member × file × label × author-class × state) that an LLM cannot compute from the current case alone
- Cannot be solved by CODEOWNERS-only routing, semantic text matching, or RAG over project docs

Every other candidate either:
- Could be solved by LLM or RAG without CG (auto-labeling, duplicate detection, triage)
- Lacks captured reasoning (backport, release, RFC, maintainer election)
- Lacks an outcome signal (role clustering as "fragility detection")
- Or doesn't satisfy the "decision–LLM gap" filter

Full reasoning and per-candidate verdicts in `03_oss_use_case_audit.md`.

## What this folder does NOT contain

- PoC implementation plan, file layout, phase breakdown, library choices → see `poc/context_graph_poc_plan.md` (the original plan written before this filtering exercise; it needs to be re-aligned with the conclusion above)
- Code, schemas, training scripts → none yet; deferred until implementation phase begins
