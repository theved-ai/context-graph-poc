# Part I — Foundations

Decide whether the workflow even deserves a CG, and define the shape of the trace. Terms used throughout are defined in `glossary.md`.

## Where a CG lives

A Context Graph is built **at the intersection of systems of record (SORs), on top of them** — never inside any single one. State transitions live in one SOR, the rationale for those transitions lives in another, and outcomes land in a third. The CG's value is the join: it is only worth building where multiple SORs already carry pieces of the same decision and no single SOR has the full picture. If the workflow lives entirely inside one system, that system's native reporting will outperform a CG.

This framing constrains everything below. Eligibility (Step 1) is really asking whether the relevant SORs exist and are joinable. Trace shape (Step 2) is the schema of that join.

## Outline

1. Verify the workflow is CG-eligible
2. Define the decision unit and the trace shape

---

## Step 1 — Verify the workflow is CG-eligible

A Context Graph is expensive to build and is only the right tool for a specific class of decision processes. Before any data work, validate that the workflow you intend to model actually needs one. The validation is five checks; the workflow is CG-eligible only if all five pass.

### A. Is the workflow a repeated decision process?

A CG is trained on a corpus of [[decision-trace]]s. A one-off decision (a strategic pivot, a one-time architectural choice) yields no corpus and cannot be modeled. The workflow must consist of decisions of the same kind, repeated often enough to leave a population of historical traces.

Examples that pass: PR reviews, support-ticket routing, deal-desk approvals, deploy gates, expense approvals, incident triage.
Examples that fail: a CEO's hiring decision for the head of a new business unit; a one-time platform-migration plan.

### B. Are input, action+reasoning, and outcome all observable?

For each decision in the workflow, you must be able to recover from the substrate:

- the state at the moment the decision was made,
- the action taken and the reasoning behind it (explicit or implicit),
- the eventual outcome / downstream impact.

If any of the three is missing, the substrate emits activity logs, not decision traces. Either modify the substrate to capture what is missing, or pick a different workflow.

The most commonly missing piece is reasoning. The second-most-commonly missing is outcome — workflows that "complete" but whose real-world impact is never linked back to the decision (a merged PR whose prod behavior is never connected to the merge event).

### C. Is the outcome non-Markov in the visible state?

Imagine showing a domain expert only the current state and the proposed action. Ask: can they predict the outcome distribution accurately?

If yes — the process is effectively Markov in the visible state, and a supervised classifier on a small set of hand-engineered features will outperform a CG. Stop here.

If no — the outcome depends on accumulated history (who has worked on what, how artifacts relate to other artifacts, which roles have engaged in similar situations before). Continue.

### D. Is the relevant history-summary not hand-engineerable?

Even when outcomes depend on history, sometimes a domain expert can write the right summary as a few aggregation queries — and a classifier on those aggregates is sufficient. A CG is justified only when the relevant history-summary is one of:

- a high-dimensional joint distribution across many typed entities,
- a structural / relational pattern (who plays an analogous role to whom), or
- a multi-entity comparison that combinatorially blows up if enumerated by hand.

Operational test: ask the domain expert to describe the features they would compute. If they can list them and you can compute them with SQL, build the classifier. If they can describe the *kind* of pattern but cannot enumerate the features — CG.

### E. Is the corpus large enough?

Structural embeddings learn from co-occurrence statistics over walks across the graph. A rough floor for usable embeddings is hundreds of trajectories; thousands is comfortable. Below the floor the embeddings are too noisy to support useful queries, regardless of how well A–D are satisfied.

### One-line filter

> A workflow is CG-eligible if and only if it consists of repeated decisions whose outcomes depend non-Markovianly on prior trajectories, the reasoning per decision is captured (explicitly or implicitly) in the substrate, the required history-summary is not tractably hand-engineerable, and the corpus is large enough to learn from.

If A–E all pass, proceed to Step 2. If any fail, the honest move is either to close the gap in the substrate (instrument the workflow, capture rationale, link outcomes) or pick a different workflow.

### Concrete signals to look for in the data

Translating the five checks above into observables a user can actually inspect in their systems:

| Check | What to look for |
|---|---|
| A. Repeated | The same kind of decision (same roles, same input artifacts, same output) has fired >100 times in queryable form. There is a ticket type, a meeting cadence, or a queue tied to it. |
| B. Input observable | At the moment the decision was made, a query against the systems would have reproduced the inputs the decider used. Cross-system is fine; missing/private is not. |
| B. Reasoning observable | One of: (i) a free-text rationale field that is actually filled in, (ii) a constrained-action format where the choice itself reveals the why (e.g., who was assigned implicitly encodes who had expertise), or (iii) a meeting transcript / decision log linked back to the artifact. |
| B. Outcome observable | There is a downstream event linkable to the decision (PR → prod incident tagged with that PR; sprint commitment → velocity hit; deal → closed/lost; deploy → SLO breach). |
| C. Non-Markov | Veteran practitioners reliably outperform juniors who have access to the same documented state. The same inputs yield different outcomes that can't be predicted without "feel." |
| D. Not hand-engineerable | The domain expert can describe the *kind* of pattern ("it depends on who's worked on similar stuff before") but cannot enumerate the columns. The would-be feature table is n × m × k mostly empty. |
| E. Volume | Hundreds of historical decisions of this exact kind in queryable form. Year+ of operational data. |

### Worked example — sprint planning

Sprint planning is a good stress test because the inputs span many systems (capacity from HR, velocity from Jira, escalations from Zendesk, roadmap from Productboard, prior commitments from CRM) and a human integrates all of them in a recurring meeting. Multi-system input is often (incorrectly) assumed to be the disqualifier for these decisions. It is not — the disqualifier almost always lies elsewhere.

| Check | Verdict | Why |
|---|---|---|
| A. Repeated | Pass | Sprint planning fires every 1–2 weeks, hundreds of times in a multi-year org. |
| B. Input observable | Pass | All input dimensions live in some system and a snapshot at sprint-start time can be reconstructed. Cross-system, but queryable. |
| B. **Reasoning observable** | **Fail** | The reasoning — "we picked ticket X over ticket Y because customer Z escalated and engineer A is the only one who knows that module and is back from leave" — happens verbally in the meeting. Jira records the ticket moved into the sprint; it does not record *why this one and not that one*. |
| B. Outcome observable | Pass | Sprint completion rate, spillover, post-deploy incidents linked to sprint items, customer-satisfaction signal. |
| C. Non-Markov | Pass | Senior EMs reliably produce better sprint plans than juniors with the same dashboard — they are using history not in the snapshot. |
| D. Not hand-engineerable | Pass | "Right ticket mix given capacity, escalations, tech-debt drag, and roadmap pressure" is a joint distribution, not a SQL query. |
| E. Volume | Borderline | ~100–200 sprints per org. For per-sprint traces, thin. For per-ticket-pull as the decision unit, thousands — fine. |

**Verdict: not bootstrap-able today; becomes bootstrap-able if the reasoning gap is closed.** Two practical closures: instrument the meeting (structured "this over that" rationale captured against each ticket pull, meeting transcripts linked back to ticket events, LLM extraction into a `decision_rationale` field), or skip bootstrap entirely and start with Part III — put an agent in the sprint-planning loop whose decisions are reasoning-stamped by construction. The "if I add this instrumentation, does the workflow become eligible?" question is itself a useful filter for whether the engineering investment is worth it.

---

## Step 2 — Define the decision unit and the trace shape

The output of this step is a concrete schema for [[decision-trace]]s: what counts as one decision in this workflow, what fields belong to its input state, what fields belong to each transition, and what fields belong to its outcome. Both the bootstrap path (Part II) and the expansion path (Part III) produce traces conforming to this schema, so the schema design constrains everything downstream.

The schema is not designed in the abstract. It is derived from a prior exercise: **enumerating all trajectory types that lead from input state to outcome**. That enumeration is the actual work of Step 2; the schema falls out of it.

### What a trajectory type is

A trajectory is one historical instance of the workflow — a specific sequence of state transitions from open to close. A trajectory *type* is a coarse-grained grouping of trajectories that share the same shape: same kind of actors at the same kind of step, same outcome class, same general arc.

Coarse types are small in number (typically 5–15 for a real workflow) and must be enumerated by hand upfront. Fine-grained patterns *inside* each coarse type are many — these can be discovered from the data later and do not need to be enumerated up front.

### Why enumerate trajectory types

The deepest reason is mathematical. The posterior the CG computes has the form

```
                 Σ_t  sim(t, E) · 1[t supports H]
P(H | E)  =  ───────────────────────────────────────
                       Σ_t  sim(t, E)
```

where `t` ranges over historical trajectories. The kernel `sim(t, E)` finds trajectories whose state is near the current evidence. The indicator `1[t supports H]` — *what counts as positive evidence for the hypothesis* — depends on the type of `t`. Two trajectories with identical input state can carry opposite evidence for the same hypothesis if they belong to different types: one ended in success, the other in failure; one had the candidate engaged, the other had them silent.

So trajectory types specify the `P(H | t)` term in the marginalization sum. Without them, the sum aggregates trajectories that point in opposite directions and the posterior is muddled.

Several downstream artifacts flow from this:

| Downstream artifact | Why it requires the enumeration |
|---|---|
| **Outcome alphabet** | Each terminal state in the enumeration is one outcome class. The dynamics layer outputs `P(outcome \| state, action)` — the support of that distribution is the outcome alphabet. |
| **Training-label rule** | Labels for the predictive head are conditioned on which type the trajectory belongs to. Same action across types yields different labels. |
| **Stratified evaluation** | Metrics reported per type produce actionable insight ("we're great in type A, poor in type B"). Aggregate metrics over an unlabeled mix obscure the answer. |
| **Trace schema** | The union of fields across all enumerated types is the schema. Missing a type means missing fields. |
| **Decision-event placement** | The same decision unit can fire at different points in different types. The state at that point differs across placements, so input-feature design must account for it. |
| **Negative-example construction** | Counterfactuals ("what if a different action was taken here?") only make sense if we know the space of alternative trajectories from that state. |
| **Sampling balance** | Frequent types crowd out rare-but-meaningful ones unless training and walk generation sample type-aware. |

### Pin down the decision unit before enumerating

A workflow trace usually contains many decision events. Only one of them is the **prediction target** the CG is being built to predict; the rest are features (for ranking) or outcomes (for evaluation). Specify three things up front:

1. **Which event in the trajectory is the prediction target.**
2. **When it fires** (which point or points in the trajectory).
3. **What state is available at that moment** (some fields exist only after the decision is made — using them at inference would be future-leakage).

The decision unit and the trajectory enumeration are mutually informative: enumerating trajectories surfaces every point where the decision could fire, and pinning the decision unit narrows which trajectory types are training-relevant vs noise.

### How to do the enumeration

Three outputs fall out of the exercise together:

1. **Closure-type taxonomy.** A small enum (typically 4–7 classes) covering every way the workflow can terminate. Each enum value should map to a meaningfully distinct hypothesis-evidence relation. If two values would be treated identically by every downstream component, merge them.

2. **Representative path list.** For each closure type, write down 1–4 representative path sequences as compact event chains:

   ```
   event(actor, target) → event(actor, target) → ... → close(closure_type)
   ```

   Aim for ~8–15 total paths across all closure types. The goal is coverage of the *qualitative variety*, not every fine-grained sequence.

3. **Decision-event placement taxonomy.** If the decision unit can fire at different points across paths, list the distinct placements (e.g., "at open time," "mid-discussion," "after a related artifact already exists"). Each placement implies different input state available at decision time and may need separate modeling treatment, because the state vector at each placement is structurally different.

### From enumeration to schema

The trace schema is mechanical to derive once the enumeration is in hand:

- **Actor types** = the union of actor roles that appear in any path.
- **Action types** = the union of event types (`comment`, `mention`, `assign`, `review`, `merge`, …) that appear in any path.
- **Required input-state fields** = every field needed to characterize state at decision time across all placements.
- **Outcome record** = `{closure_type ∈ taxonomy, closed_by, closed_at, time_to_close, …}` plus any closure-type-specific fields.
- **Optional fields** = anything that appears in some paths but not others, with documented null semantics.

The schema then becomes the contract every downstream component reads from. Where it lives in code (Pydantic dataclass, JSON Schema, protobuf, typed table) is implementation; the field set is what matters.

### Hypothesis–evidence mapping

The last artifact of Step 2 is a table: for each trajectory type × each candidate value of the hypothesis variable, what evidence does this trajectory carry? Positive, negative, irrelevant, or weighted somewhere in between. This table is literally the implementation of the `1[t supports H]` indicator in the marginalization sum — when the predictive head is trained in Step 8, this is the function that generates labels for each historical decision event.

### Coarse vs fine granularity — what to enumerate now vs let the data surface

The enumeration produces two levels of granularity, and only the coarse level is required upfront:

- **Coarse types** = closure-type-keyed buckets, plus a small number of arc shapes within each (typically 2–4 per closure type). Enumerated by hand. Used for outcome alphabet, label conditioning, stratified eval. **Required output of Step 2.**
- **Fine patterns** = specific event sub-sequences within each coarse type. Many; data-driven; emerge from clustering over actual trajectories once the symbolic graph and embeddings exist. **Not required until later steps.**

Step 2 closes when the coarse taxonomy is locked, not when every fine pattern has been documented.

### Output of Step 2

By the end of this step, five artifacts must be locked:

1. **Decision unit specification** — what is predicted, when it fires, what state is available at decision time.
2. **Closure-type taxonomy** — the small enum that becomes the outcome alphabet.
3. **Representative path enumeration** — 8–15 paths covering the closure types.
4. **Trace schema** — field list with types and optionality, derived mechanically from (2) + (3).
5. **Hypothesis–evidence mapping table** — per-type indicator function for the marginalization sum.

These five define the contract that every component in Parts II and III consumes. Lock them before writing any extraction or graph code.
