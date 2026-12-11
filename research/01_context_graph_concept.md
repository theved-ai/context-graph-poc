# What Is a Context Graph

A Context Graph (CG) is **infrastructure for capturing decision traces** — the reasoning that connects observed state to actions taken — and turning those accumulated traces into a queryable world model that can simulate, predict, and surface precedent for future decisions.

The term "graph" is partially misleading. The actual artifact is a **typed multigraph plus structural embeddings plus (optionally) a learned dynamics model**, where the graph itself emerges from accumulated activity rather than being designed upfront.

## Decision trace — the unit a CG is built from

Operational definition (this is the testable one):

> **A decision trace is a trajectory in which all three of (input state, action taken + its reasoning, observed outcome) are captured.**
> **A CG can be constructed only over a corpus of decision traces. A corpus of pure state-transition logs (input + action + outcome, no reasoning) yields an activity log — useful for analytics but not enough to learn the decision-generating function.**

The three components in detail:

| Component | What it is | Why it matters |
|---|---|---|
| **Input state** | The situation observable at decision time — entities involved, attributes, relationships, prior trajectory context | Defines the query; required for computing similarity to past cases |
| **Action + reasoning** | What was decided AND why. Reasoning may be explicit (text rationale, policy citation, precedent reference) or implicit (the action itself encodes a judgment — e.g., who reviewed encodes who had expertise + authority) | Without reasoning, the model picks up spurious correlations between input features and actions, missing the actual decision logic |
| **Outcome** | What happened after — direct (was the decision reversed, did the proposed change succeed) or proxy (downstream consequences observable later) | Provides the training signal that lets the model weight precedents by which past decisions actually worked |

**The trace–log distinction is the single most important architectural point in the entire framework:**

| Activity log | Decision trace |
|---|---|
| (input, action, outcome) recorded | (input, action + reasoning, outcome) recorded |
| Tells you *what* happened | Tells you *what* happened *and why* |
| Suitable for audit, replay, analytics | Suitable for learning the decision-generating function |
| Yields a knowledge base / event store | Yields a CG-trainable corpus |
| Risk: model learns spurious correlations | Reasoning grounds the model in actual decision logic |

In practice, most enterprise systems produce activity logs. Turning them into decision-trace corpora requires either (a) explicit instrumentation that captures rationale at decision time, or (b) the discovery that some implicit signal in the data encodes the reasoning (e.g., past engagement patterns implicitly encoding expertise). Without one of these, building a CG over the data is premature.

## The problem CG addresses — the "two clocks" gap

Per Akoratana's framing, every organization runs on two clocks:

| State clock | Event clock |
|---|---|
| Captures *current truth* | Would capture *how truth came to be* |
| CRMs, ERPs, ticket systems, codebases | Mostly missing — lives in Slack, deal desks, maintainer heads |
| What was approved | Why it was approved, what was considered |
| Final config value | The argument that led to changing it |

Most enterprise software stores state only. The *reasoning that produced the state* is unstructured and lossy — and exactly the part that AI agents need access to in order to operate autonomously rather than just complete tasks.

Three structural obstacles make this hard:

1. **Partial observability** — black-box systems, legacy stacks, emergent multi-actor behavior.
2. **No universal ontology** — every organization has unique entities and semantics.
3. **Constant change** — modeling a moving target, not a static reality.

A CG addresses these by **letting the schema emerge from accumulated agent/human trajectories** rather than being engineered up front, by **emitting decision traces at execution time** (write path) rather than reconstructing them post-hoc via ETL (read path), and by **encoding structural patterns as embeddings** rather than relying on a hand-built ontology.

## The three layers of a Context Graph

A mature CG artifact has three distinct layers, each supporting different queries:

| Layer | Form | Powers |
|---|---|---|
| **L1 — Symbolic graph + event log** | Append-only event table + typed multigraph (NetworkX or graph DB) | Audit, exact lookup, filter, replay |
| **L2 — Structural embeddings** | Per-node dense vectors learned over the typed graph (metapath2vec, GraphSAGE, struc2vec) | Precedent retrieval, role clustering, structural analogy |
| **L3 — Dynamics model** | `f(state_signature, action) → outcome distribution` over L2 embeddings | Outcome prediction, counterfactual simulation, "what-if" |

L1 is the source of truth. L2 makes the graph queryable by similarity rather than exact match. L3 turns the artifact from a search index into a world model — the qualitative leap that distinguishes a CG from a clever knowledge base.

## Two distinct value propositions inside the CG concept

The blogs blend two related but separable value propositions. The distinction matters for evaluating whether a use case actually needs CG.

| Prop A — *Mechanism value* | Prop B — *Application value* |
|---|---|
| "Learn structural patterns from accumulated typed-graph activity" | "Support precedent-driven decisions with outcome simulation" |
| Useful for: analytics, retrieval, insight, descriptive maps | Useful for: decision support, automation, prediction |
| Requires: accumulated activity, joint distributions over entities | Requires: repeated decisions with reasoning + outcomes captured |
| Example outputs: role clusters, bus-factor maps, structural analogs, onboarding paths | Example outputs: deal-desk precedent retrieval, deploy outcome simulation, exception approval suggestions |
| Validation: does the structural map make sense? | Validation: does the decision support actually beat the alternatives, measured on held-out outcomes? |

Both are legitimate. **Prop B is the stronger and more defensible claim** — it is what the blogs centrally argue for and what the example companies (PlayerZero, Maximor, Regie) actually deliver. **Prop A is a useful byproduct** of building the L1+L2 layers but doesn't, on its own, justify the operational complexity of a CG over simpler tools.

Many candidate use cases that look "CG-shaped" actually instantiate only Prop A. Without Prop B, they could often be served by simpler infrastructure.

## How CG differs from related approaches

| | Captures | Time it captures | Output |
|---|---|---|---|
| Data warehouse (Snowflake, Databricks) | reads | post-hoc, via ETL | analytics queries |
| Knowledge graph | static facts, predefined ontology | static | exact-match retrieval |
| Vector DB / RAG | semantic similarity over content | query-time | semantically similar documents |
| Memory systems | recent prior interactions | streaming | recall of past turns |
| MCP / tool wiring | API surfaces | no time dimension | extends agent capability |
| **Context Graph** | **decision traces, why-links, outcomes** | **at decision time, write path** | **precedent retrieval + structural analogy + outcome simulation** |

The decisive distinctions:

- **vs RAG / vector DBs:** semantic similarity returns documents that *talk about the same thing*; structural similarity returns cases that *played the same role in decision dynamics*. Two PRs with identical descriptions can have totally different decision outcomes; two PRs with very different descriptions can be structurally analogous. The CG captures the latter signal.

- **vs knowledge graphs:** knowledge graphs require designing the ontology up front. CGs let nodes and edges emerge from accumulated trajectories. The schema is the output, not the input.

- **vs memory:** memory captures *what happened*. CG captures *the reasoning shape*, indexed so that future situations can retrieve analogous past reasoning.

## Real-world applications referenced in the source material

From the Foundation Capital piece, the named companies and their domains:

| Company | Domain | What the CG models |
|---|---|---|
| **PlayerZero** | Production engineering | Code, configs, deploys, incidents, on-call engineers; predicts production failures from proposed code changes |
| **Maximor** | Finance (close, cash, accounting) | Reconciliation decisions, exception logic; syncs state to ERP while owning the decision layer |
| **Regie** | Sales engagement | Account, deal, discount, approver, precedent — replacing Outreach/Salesloft for mixed human-agent teams |
| **Arize** | LLM/agent observability | Adjacent layer — monitors how agents reason, where they fail, decision quality over time |

Other domains where the CG framing applies (per the same blogs):
- Customer support escalation (CRM + ticket + Slack + escalation chains)
- Contract / quote-to-cash (exception-heavy pricing and approval flows)
- Underwriting (applications + policies + exceptions + underwriters)
- Compliance review (policies + decisions + exception precedent)

**Common pattern:** all are workflows where decisions concentrate at the intersection of multiple systems, where exception logic is the norm rather than the edge, and where "it depends" is the honest answer that requires precedent to resolve.

## Why CG matters for systems-of-record specifically

This is the trillion-dollar framing in one sentence:

> **State transitions in systems of record (Salesforce, Workday, SAP, ServiceNow, GitHub) are gated on human operators specifically because the reasoning that drives those transitions has never been captured. Capturing that reasoning — turning activity logs into decision traces — is what dissolves the gate.**

The progression a CG enables:

| Maturity | Software's role | Human's role |
|---|---|---|
| Pre-CG (today) | Records state transitions humans perform | Holds the reasoning; every transition requires human input |
| CG-augmented | Proposes the transition with reasoning citation | Approves or overrides; reasoning now visible to model |
| CG-mature | Performs routine transitions autonomously with audit trail | Handles novelty, policy changes, edge cases — feeds back as new training data |

The human bottleneck dissolves not because the human is removed, but because the reasoning that lived only in their head is now a first-class data artifact. The same artifact powers retrieval, prediction, simulation, and audit.

## Fundamental limit — CG is always bounded by observed outcomes

A first-class limitation worth being explicit about: **a CG can only predict outcomes it has seen in the training corpus.** If a system has historically produced N outcome classes and a new (N+1)-th class emerges, the CG cannot predict it until trajectories with that outcome accumulate.

Practical implications:

- **Full autonomy is impossible.** Real systems evolve — new failure modes, new decision contexts, new outcome categories appear continuously. The CG is always one step behind the leading edge.
- **The honest deployment pattern is hybrid.** CG handles the known outcome space well; humans handle novelty and feed the new trajectories back as training data for the next model refresh.
- **CGs degrade gracefully on novelty.** When a query's state lands far from any known precedent (low neighborhood density), the model should report low confidence — not confidently extrapolate.
- **The corpus drift problem.** As the system evolves, older trajectories may become misleading. Time-weighted training (decay older trajectories) is often necessary in production.

This isn't a defect — it's the same limit any data-driven system has. The framing matters because it sets correct expectations: CG is decision support and partial automation, not omniscient prediction.

## CG as automatic state engineering for non-Markov stochastic decision processes

This section gives the precise mathematical specification of what CG is for. It is the framing that survives the most critical scrutiny and the one that should be used to evaluate any candidate use case.

### Stochastic, Markov, non-Markov — the relevant subclassification

A decision-making process is a stochastic process: outcomes are random variables drawn from a distribution conditioned on inputs. The relevant subclassification is by **memory**:

| Within stochastic processes | What it means | `P(outcome | history)` reduces to |
|---|---|---|
| **Independent events** | Each outcome independent of prior outcomes | `P(outcome)` |
| **Markov** | Outcome depends only on current state and action | `P(outcome \| state, action)` |
| **Non-Markov** | Outcome depends on accumulated history beyond current state | `P(outcome \| state, action, history)` — the conditioning on history is essential |

All three are stochastic; the distinction is how much memory is needed. **CG's domain is the non-Markov subclass.**

### The state-representation insight

A subtle and important point: **whether a process is Markov or non-Markov depends partly on how you define the state.**

```
Same process — predicting whether a PR will merge cleanly

State definition A (minimal):  PR's current attributes only (files, author name, label)
  → Process is NON-MARKOV — outcomes depend on accumulated author + file history not in state

State definition B (rich):     PR attributes + author's full past PR stats + file's regression history
                               + reviewer pool's recent activity + joint engagement patterns
  → Process is APPROXIMATELY MARKOV — the enriched state includes the relevant history
```

If you can hand-engineer state definition B, you can use a classical classifier or LLM with feature context. **CG matters specifically when state definition B is impractical to hand-engineer** — when the history-summary you'd need to construct is too high-dimensional, too relational, or too combinatorially complex to specify by hand.

### CG = learned sufficient statistic of history

Restating the architectural claim of CG in this language:

> **A non-Markov stochastic decision process can be made effectively Markov by enriching the state representation to include a summary of relevant history. The CG's structural embedding `e_t` is exactly such a summary — it serves as a learned sufficient statistic that compresses the relevant past into a vector, recovering (approximately) the Markov property in embedding space.**

The trade-off this captures:

| Approach | State | Process classification | Tractability |
|---|---|---|---|
| Raw current features only | Minimal | Non-Markov in this state | Easy to compute, weak predictions |
| Hand-engineered history aggregates | Rich, designed | Approximately Markov | Tractable only if features can be enumerated |
| **CG learned embedding** | **Embedding in ℝ^d** | **Approximately Markov in embedding space** | **Tractable; embedding learned from corpus** |

This explains both **why CG is necessary** (when hand-engineering fails) and **why it works** (the embedding is a learned sufficient statistic, not magic).

### The hand-engineerability spectrum

The decisive practical question for evaluating a candidate use case is whether the relevant history-summary is hand-engineerable:

| Signal type | Example | Hand-engineerable? | Right tool |
|---|---|---|---|
| Single-entity scalar | author's past merge rate | Yes (one SQL query) | Classifier on tabular features |
| Aggregate statistics | average review cycles per label | Yes | Classifier |
| Sliding-window features | PR count to file in last 30 days | Yes | Classifier with feature engineering |
| Low-dim cross-interactions | (author × label) merge rate | Yes (more SQL) | Classifier with interaction features |
| **High-dim joint distributions across typed entities** | `P(member is right mention \| file × author class × label × current state × member's engagement pattern)` | **No — combinatorial explosion** | **CG (structural embeddings)** |
| **Structural / relational patterns** | "this file plays the same role as that file even though never co-touched" | **No — requires inferring role-equivalence in learned space** | **CG (structural embeddings)** |
| **Multi-entity comparison over time** | "this contributor's engagement pattern is analogous to that contributor's" | **No — requires learned similarity over multi-entity histories** | **CG (structural embeddings)** |

The boundary is sharp: **CG is appropriate when the relevant "feature" is a relationship across multiple typed entities or a high-dim joint distribution that cannot be enumerated by hand without combinatorial blowup.**

### Why hand-engineering fails — the combinatorial argument

Concretely, for our chosen use case (mention routing): to hand-engineer features, you would need to compute, for every (community-member, file, label, author_class, time-window) tuple, an empirical engagement rate. For ~100 members × 200 files × 55 labels × 4 author classes × 7 days, that's roughly 30M cells — most of them empty because of data sparsity. You'd then need smoothing, regularization, dimensionality reduction, and you'd still produce something worse than what a 128-dimensional learned embedding delivers in minutes of CPU training.

A learned embedding captures the same joint distribution information in a compact, dense vector that:
- Generalizes across sparsely-populated cells via structural similarity
- Composes naturally with cosine-similarity retrieval for the posterior calculation
- Updates incrementally as new trajectories accumulate

This is the precise mathematical reason CG works for this class of problem.

### CG as "deep learning for relational data"

This places CG in a recognizable lineage:

| Era | Problem | Old approach | New approach |
|---|---|---|---|
| Vision (pre-2012) | Image classification | Hand-engineered features (SIFT, HOG) | CNNs (learned features) |
| NLP (pre-2018) | Text classification | Hand-engineered features (bag-of-words, tf-idf, parse trees) | Transformer embeddings (learned features) |
| **Relational/decision data (now)** | **Decision over typed graph with non-Markov history** | **Hand-engineered joint statistics** | **CG / structural embeddings (learned features)** |

In each era, the transition happened when the relevant signal became too complex for humans to hand-specify, and **learning the representation directly from data** became more effective than designing it. CG is that transition for *structured, multi-entity, history-dependent decision data.*

### What this rules in and rules out

**In:** processes where history-dependence is rich and not summarizable by simple aggregate statistics — mention routing, deal-desk precedent, deploy outcome simulation, incident routing, exception approval.

**Out — deterministic systems:** input validation, type checking, syntactic transformations. No probability to model.

**Out — Markov in trivial state:** auto-labeling, single-document classification, code-correctness review on isolated diffs. Outcome derivable from current input.

**Out — non-Markov but easily hand-engineered:** "predict churn given last 30 days of usage" — the relevant statistics can be computed directly. No embedding needed.

**Out — non-Markov but data-starved:** rare one-off decisions (release naming, maintainer election). Insufficient volume to learn embeddings.

## Math foundations — how a CG actually computes a posterior

This is essential because most of the substantive disagreement about "is this really a CG use case" boils down to whether the posterior calculation is meaningful for the use case at hand.

### Setup

```
H  =  hypothesis        (a possible outcome the query asks about, e.g. s' = merged)
E  =  evidence          (current state + proposed action + graph context)
t  =  a single past trajectory in the corpus, with observed outcome s_t
```

Goal: compute `P(H | E)` — the posterior probability of the hypothesis given the evidence.

### Two equivalent decompositions

**Classical Bayes (joint inversion):**

```
                P(E | H) × P(H)
P(H | E)  =  ─────────────────────
                     P(E)
```

Requires estimating likelihood `P(E|H)`, prior `P(H)`, and evidence `P(E)` as distributions over the data — typically intractable when the evidence space is a heterogeneous typed graph (no parametric form fits).

**Latent-variable marginalization (the Akoratana form):**

```
P(H | E)  =  sum over trajectories t  of   P(H | t) × P(t | E)
```

Introduces the trajectory `t` as a latent variable and marginalizes over it. Requires per-trajectory:
- `P(t | E)` — relevance of trajectory t to the evidence (computed via structural-embedding similarity)
- `P(H | t)` — outcome match (typically the indicator `1[s_t = H]`, or a smoothed version)

### Why they're equivalent

Under the conditional independence assumption `H ⊥ E | t` (once you know the precedent trajectory, the raw evidence adds no new information about H), the two forms are algebraically equivalent. The derivation uses only the chain rule, total probability, and that CI assumption:

```
P(H | E)  =  Σ_t  P(H, t | E)              by total probability over t
          =  Σ_t  P(H | t, E) × P(t | E)   by chain rule
          =  Σ_t  P(H | t) × P(t | E)      by H ⊥ E | t
```

### Why CGs use the latent-variable form

Three reasons it's not just equivalent but **preferable** in this setting:

1. You cannot estimate `P(E | H)` directly when E is a graph subview. No parametric form fits a heterogeneous typed graph.
2. The trajectory corpus is what you actually have — N historical decisions, each a (trajectory, outcome) pair. The latent-variable form turns each into a voting expert.
3. The graph defines `P(t | E)` for free — structural embeddings give you a learned similarity kernel. That kernel is the whole reason to build a CG in the first place.

### The concrete estimator (Nadaraya–Watson / kernel-density Bayes)

Substituting:
- `P(t | E)` ∝ `sim(e_E, e_t)` (cosine of structural embeddings, optionally exponentiated and temperature-scaled)
- `P(H | t)` ≈ `1[s_t = H]`

Gives:

```
                   Σ_t  sim(E, t) × 1[s_t = H]
P(H | E)  ≈   ───────────────────────────────────
                        Σ_t  sim(E, t)
```

That is: **similarity-weighted vote across relevant precedents.** In statistics this is Nadaraya–Watson kernel regression; in ML it is soft k-nearest-neighbors; in Bayesian ML it is non-parametric / empirical Bayes. All names for the same computation.

### Calibration caveat

Raw similarity-weighted vote-shares are not calibrated probabilities — they are over-confident. Any real CG deployment must apply Platt scaling or isotonic regression on held-out data so that "model says 0.7" corresponds to ~70% empirical hit rate. Reported posteriors should also include neighborhood density (how many high-similarity precedents contributed) so users can distinguish confident predictions from sparse-neighborhood guesses.

## The framing that survived all the critique

The defensible statement of what a CG is, after stripping marketing-adjacent claims:

> A Context Graph is a typed multigraph plus structural embeddings (plus optionally a learned dynamics model), constructed from accumulated decision-trace events, that supports posterior queries `P(outcome | new evidence)` via similarity-weighted retrieval over historical precedent trajectories — for decisions where (a) the joint distribution over multiple typed entities is what determines the right answer, (b) input + reasoning + outcome are all observable in the data, and (c) no simpler tool (LLM-on-current-case, RAG, vector DB) produces the same answer quality.

Use cases that don't meet (a)–(c) don't need a CG, even if they superficially involve "decisions" or "structured data." This is what the eligibility framework in the next document operationalizes.
