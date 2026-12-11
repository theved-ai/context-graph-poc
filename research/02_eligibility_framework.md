# When Is a Use Case Actually CG-Eligible

This document defines the **prerequisites** a candidate use case must satisfy for Context Graph to be the right tool — as opposed to LLM-alone, RAG, or a vector database. Each prerequisite ties back to a specific structural feature of what a CG is (per `01_context_graph_concept.md`), so the framework is not an arbitrary filter — it's derived from the architecture itself.

## The six prerequisites

A use case qualifies for Context Graph (in the strong Prop B sense) **if and only if all six** hold. If any one fails, simpler infrastructure is the honest choice.

| # | Prerequisite | Plain statement |
|---|---|---|
| 1 | **Repeated decision** | The same class of decision is made many times over the corpus lifetime. |
| 2 | **Input observable** | The state at decision time (entities involved, attributes, relationships, timing) is in the data we can ingest. |
| 3 | **Reasoning observable — explicit OR implicit** | The *why* of past decisions is recoverable. Explicit: text/comment/policy citation. Implicit: the *action itself* encodes the judgment (e.g. who reviewed = who had expertise + authority). |
| 4 | **Outcome observable** | Some signal — even a noisy one — that past decisions produced good or bad results. |
| 5 | **Joint-distribution dependence** | The right answer depends on patterns across multiple typed entities (file × actor × time × label × state), not on any single one. |
| 6 | **Sufficient volume** | Enough past decisions to train embeddings to convergence (~1000+ trajectories as a rough floor for OSS-scale heterogeneous graphs). |

A seventh prerequisite acts as a redundancy filter:

| 7 | **Decision–LLM gap (non-Markovian outcome dependence)** | The outcome distribution depends on accumulated history of past trajectories and their outcomes, not just on the current state + action. If `P(outcome \| state, action)` is Markovian, an LLM with the right context can compute it and CG is over-engineering. |

### The Markovian / non-Markovian formulation of prerequisite 7

This is the cleanest information-theoretic statement of when CG is necessary:

> **Markovian outcome:** `P(outcome | current state, action)` depends only on the current state and the proposed action. The history beyond what's encoded in the current state adds no information. **→ LLM with context is sufficient. No CG.**

> **Non-Markovian outcome:** `P(outcome | current state, action)` requires the joint distribution `P(outcome | prior trajectories that produced specific outcomes, current state, action)`. The outcome depends on accumulated history that cannot be summarized by current-state features alone. **→ CG is the right tool.**

Concrete examples:

| Decision | Markovian or not | Reason | Right tool |
|---|---|---|---|
| Auto-label this issue | Markovian | Outcome depends on issue text + label taxonomy — both available now | LLM |
| Classify code-correctness in a PR | Markovian | Outcome depends on diff content + project conventions — both available now | LLM |
| Who should be mentioned to unblock this issue | Non-Markovian | Outcome depends on each community member's accumulated past engagement distribution — cannot be inferred from the current issue alone | CG |
| Will this PR cause a regression | Mixed | Diff content (Markovian, LLM) + author/file historical regression rate (non-Markovian, CG prior) | Hybrid |
| Predict outage from author + module + day with no diff | Non-Markovian but weak | Strictly non-Markovian, but the dominant signal (diff) is missing from inputs | Neither well; needs diff added |

This formulation subsumes the joint-distribution prerequisite (5): non-Markovian dependence is precisely what makes the outcome a function of accumulated joint history rather than current-state features. The two prerequisites are aspects of the same structural property.

### The operational test — "can a human hand-engineer the right feature set?"

Even within non-Markov stochastic decision processes, CG is not always the right tool. Sometimes the history-dependence is summarizable by simple aggregate statistics that a human can compute directly. The decisive operational question is:

> **Can a human enumerate, in advance, the right feature set that captures the relevant history — such that the process becomes effectively Markov in the engineered state?**

- **If yes** → use a classical classifier or LLM with engineered features. CG is over-engineering.
- **If no** — specifically because the relevant patterns are joint distributions across multiple typed entities, structural/relational invariants, or multi-entity comparisons — **CG is the right tool**. The embedding learns the representation that hand-engineering cannot specify.

This test sharpens prerequisite 7 (decision–LLM gap) into a concrete decision rule. The hand-engineerability boundary is described in detail in `01_context_graph_concept.md` (section: *The hand-engineerability spectrum*). The summary:

| Signal hand-engineerable as | Use |
|---|---|
| Single-entity scalar (rate, count) | Classifier on tabular features |
| Aggregate statistics, sliding-window | Classifier with feature engineering |
| Low-dim cross-interactions | Classifier with interaction features |
| **High-dim joint distributions across typed entities** | **CG** |
| **Structural / relational patterns (role-equivalence, multi-entity analogy)** | **CG** |

### Why this test is decisive in practice

For most decisions you can ask whether the right feature is something a domain expert could write down in a few SQL queries. If yes — there is no embedding work to do; standard ML works.

The CG-eligible band is decisions where the right feature is a high-dimensional joint statistic that would require enumerating cross-products of multiple entity types and time windows — a feature space too large to populate with meaningful counts (sparsity), too high-dimensional to model classically (curse of dimensionality), and too relational to capture with single-entity aggregates. In that band, learning the representation from a trajectory corpus is the only tractable approach. That is CG's specific niche.

## Why each prerequisite matters — derived from what CG is

### Prerequisite 1: Repeated decision

**Ties back to:** L2 structural embeddings require trajectory volume to converge. Embedding methods (metapath2vec, GraphSAGE) need many sample sequences over the graph to learn meaningful representations.

**What it excludes:** one-off decisions where no precedent corpus exists — release-naming, major architectural pivots, maintainer elections, organizational restructuring. These are judgment calls without a meaningful "similar past case" set.

### Prerequisite 2: Input observable

**Ties back to:** posterior calculation `P(H | E)` requires E to be representable. If the relevant evidence — files, actors, labels, timing, prior state — isn't in the ingested data, you cannot compute embeddings for the query state, let alone retrieve similar precedents.

**What it excludes:** decisions where the deciding entity weighed information outside the data substrate. For OSS this most often means information from Slack threads, maintainer meetings, private RFC discussions, or external knowledge of the contributor.

### Prerequisite 3: Reasoning observable — explicit or implicit

**Ties back to:** the entire point of a CG is capturing the "why" alongside the "what." If past decisions exist only as actions with no recoverable reasoning, the CG learns spurious correlations — it picks up on whatever happens to co-vary with the action, not on the actual decision logic.

**Two valid forms:**

- **Explicit reasoning:** rationale captured in text (review body, close comment, policy citation, cross-reference to precedent). High signal, low coverage in practice.
- **Implicit reasoning:** the action itself encodes a judgment. Example: a community member merging a PR implicitly asserts "I have authority + topical fit for this code area." Aggregating many such actions reconstructs the underlying expertise distribution without anyone ever writing it down.

**What it excludes:** decisions where reasoning lives off-platform with no implicit proxy in observable actions. Example: a maintainer decides offline whether to backport a fix, then opens the backport PR. The PR is visible, but neither the backport reasoning nor a useful implicit signal (no decision frequency, no alternative consideration) is captured. Training on these teaches the model nothing about *when* backports happen — only that they sometimes do.

### Prerequisite 4: Outcome observable

**Ties back to:** L3 dynamics model and outcome-grounded retrieval both require an outcome signal as a training target. Without it, the CG can retrieve "structurally similar" precedents but cannot weight them by which past decisions actually worked. The posterior `P(outcome | E)` becomes uncomputable when outcome is missing from the training corpus.

**Acceptable forms:**

- **Direct outcome:** the decision was reversed (e.g. PR reverted, dup classification withdrawn, issue reopened).
- **Proxy outcome:** downstream observable consequences (e.g. regression issue filed within 30 days, hotfix PR follows, build broke immediately after merge).
- **Engagement outcome:** for routing decisions, did the intended action follow (e.g. did the mentioned person actually engage, did the review actually happen)?

**What it excludes:** decisions where there's no follow-up signal of any kind. Example: triaging an issue as "wontfix" — once it's closed, no observable signal tells you whether that was the right call. The decision is final and silent.

### Prerequisite 5: Joint-distribution dependence

**Ties back to:** this is the prerequisite that *distinguishes CG from every simpler tool*. CG-unique value comes from learning joint distributions over multiple typed entities (the "structural" part of structural embedding). If the right answer depends only on properties of one entity at a time, you don't need a graph — you need a classifier or a vector DB.

**Concrete test:** can the right answer be derived from any single entity's attributes alone? If yes — vector DB or classifier suffices. If no, and it requires composing across (file × actor × label × time × state), CG is the appropriate tool.

**What it excludes:** decisions that are essentially single-entity classifications. Auto-labeling an issue is `f(issue text) → label` — single entity. Triaging code-correctness in a PR is `f(diff) → verdict` — single entity. Neither needs CG.

### Prerequisite 6: Sufficient volume

**Ties back to:** structural-embedding methods are empirically robust around 1000+ trajectories for heterogeneous graphs at the OSS scale (5–7 node types, 10⁴ nodes). Below that, embeddings overfit; above that, the marginal benefit of more data flattens but doesn't hurt.

**What it excludes:** narrow decision classes that happen too rarely (e.g. there might be 5–10 backports per year in a mid-size repo; not enough to train).

### Prerequisite 7: Decision–LLM gap

**Ties back to:** the engineering principle that you should not build a CG to do something an LLM with retrieval handles natively. CG is a serious investment in infrastructure; it must clear the bar of "what does this give me that the simpler tool doesn't."

**Concrete test:** if a competent LLM reading the current case (with access to project docs via RAG) produces an answer of comparable quality to what the CG would produce, CG is not justified. The two flagship gaps:

- **Joint historical distributions** — LLMs cannot compute `P(reviewer | author × file × label × past joint patterns)` from a single example. CG can, by aggregating across trajectories.
- **Structural equivalence** — LLMs find textually similar items; they don't find items that play *analogous roles* in decision dynamics despite different vocabulary. CG does via structural embeddings.

## A sharper one-line statement of the framework

Combining prerequisites 3, 5, and 7 into one operational statement:

> **A workflow is CG-eligible if and only if it involves repeated state transitions whose outcome depends non-Markovianly on prior trajectories across one or more systems, and the reasoning driving those transitions is captured (explicitly or implicitly) in the data substrate.**

This single sentence is sufficient for most practical screening decisions. The six-prerequisite checklist exists to make the screening rigorous and discoverable; the one-liner is the gist.

## How the prerequisites converge to what CG *is*

The prerequisites are not arbitrary — each maps to one specific feature of the CG architecture:

| Prerequisite | Feature of CG it justifies |
|---|---|
| 1. Repeated decision | L2 embedding training requires trajectory volume |
| 2. Input observable | Query embedding must be computable from observable evidence |
| 3. Reasoning observable | The "why-link" capture that distinguishes CG from activity logging |
| 4. Outcome observable | L3 dynamics model + outcome-grounded retrieval need supervision |
| 5. Joint-distribution dependence | The heterogeneous-graph structure of L1+L2 |
| 6. Sufficient volume | Statistical convergence of embedding methods |
| 7. Decision–LLM gap | The pragmatic justification for the operational complexity |

If a use case satisfies all seven, **every layer of the CG architecture is doing real work.** If it satisfies only some, you are building too much machinery for the problem.

## Decision tree: when to drop CG for a simpler tool

```
Does the answer depend on the CURRENT case content (text, code) only?
  └─ YES → LLM-on-current-case is sufficient. No CG.
            (Examples: auto-labeling, code-correctness review, summarization)

Does the answer come from finding semantically similar past content?
  └─ YES → RAG / vector DB is sufficient. No CG.
            (Examples: documentation Q&A, FAQ matching)

Does the answer require composing across multiple typed entities AND
require precedent that depends on accumulated patterns AND
have observable outcomes for training?
  └─ YES → Context Graph is the right tool.
            (Examples: deal-desk precedent, deploy outcome simulation,
             expertise-based routing, exception approval)

Does it require composing across entities BUT have no outcome signal?
  └─ Use heterogeneous graph + embeddings (Prop A only) for analytics/insight.
     Don't claim it's a full CG. Don't expect prediction or counterfactual.
```

## What the framework rules out — sharp examples

| Use case | Failing prerequisite | Right tool instead |
|---|---|---|
| Auto-label an issue (`bug`/`enhancement`/`docs`) | (5) Joint-distribution — it's `f(issue text) → label`, single-entity | LLM with project taxonomy |
| Summarize a long PR thread | (1) Not a repeated *decision*; (4) No outcome to predict | LLM summarization |
| Find documents discussing topic X | (5) Single-entity; (4) No outcome involved | Vector DB / RAG |
| Decide whether to backport this fix | (3) Reasoning lives off-platform; (6) Too few backports for volume | Human + checklist |
| Choose name for next major release | (1) One-off decision, no corpus | Discussion / vote |
| Classify a duplicate based on symptom match | (3) Reasoning is content-based, not structural; (5) Pure-structure is the wrong signal | RAG + LLM (text similarity), optionally CG-augmented |
| Predict outage probability from author + module + day alone | (3) Reasoning depends on diff content, not structure; (5) Joint distribution exists but misses the dominant signal | LLM diff classifier + CG as weak prior |

## What the framework leaves intact — the CG-defensible band

Use cases that pass all prerequisites in OSS substrate are narrow. The detailed per-candidate audit in `03_oss_use_case_audit.md` shows that the surviving set is essentially one use case: **community-member mention / engagement routing**. Other candidates either fail on observability of reasoning/outcome, fail the decision–LLM gap (LLM can do it), or fail on joint-distribution dependence (single-entity decisions).

The framework's narrowness when applied to OSS is itself an honest finding — it tells us OSS is a thinner substrate for CG than enterprise workflows (deal desks, deploy systems, exception approvals) where multiple of the prerequisites are routinely met for many decisions per workflow. But OSS has enough for a defensible PoC of the one use case that does qualify.

## A note on the fundamental limit (bounded outcome space)

Even when all seven prerequisites are met, a CG can only predict outcomes it has seen in the training corpus. If a system has historically produced N outcome classes and a new (N+1)-th class emerges, the CG cannot predict it until trajectories with that outcome accumulate.

This is not a defect — it's the same limit any data-driven system has. The framing matters because it sets correct expectations: **CG is decision support and partial automation, not omniscient prediction.** A production CG must be paired with:

- **Confidence reporting:** queries should return posterior + neighborhood density, so users distinguish confident predictions from sparse-neighborhood guesses
- **Fallback to humans for low-confidence cases:** when the query state lands far from any known precedent, route to a human and capture their new decision as a new trajectory
- **Continuous retraining:** as new outcome classes emerge and new precedents accumulate, the model must refresh — typically weekly or monthly for active corpora

The CG is always one step behind the leading edge of the system's evolution. That's acceptable; pretending otherwise sets up the deployment to fail when novelty appears.
