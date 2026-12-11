# Part II — Bootstrap the CG

The goal of Part II is to produce a first usable CG from data that already exists, before any agent is in the loop. The raw material is **historical data drawn from each system of record (SOR) that touches the workflow** — bootstrap is the act of joining those per-SOR histories into a single trace corpus. Because no agent emitted these traces at execution time, the input/reasoning binding has to be reconstructed retrospectively — and this reconstruction is lossy in named ways that the rest of the bootstrap must be honest about.

Prerequisites: Part I is complete — the workflow is CG-eligible and the trace schema is locked.

## Outline

3. Identify the historical data substrate
4. Reconstruct decision traces from historical data
5. Materialize the symbolic graph
6. Generate the trajectory corpus (walks)
7. Train structural embeddings
8. Define and train the predictive heads
9. Evaluate the bootstrap CG against the right baseline
10. (Optional) Train a dynamics layer for counterfactuals

---

## Step 3 — Identify the historical data substrate

The substrate has three layers, all of which must be present for bootstrap to be viable:

1. **Systems of record** — where state transitions of the workflow already live: GitHub for OSS / engineering workflows, Jira for engineering work, Salesforce for deals, Zendesk for support, deployment systems for release events.
2. **Unstructured rationale sources** — where the *why* behind each transition plausibly lives: Slack channels, meeting transcripts (Fireflies / Granola / Otter), free-text ticket comments, PR descriptions, decision-log docs (Notion / Confluence).
3. **Outcome / impact channels** — where the downstream consequence is observable: prod monitoring, incident postmortems, customer-satisfaction signals, business metrics, downstream ticket events.

If any of the three layers is empty for the chosen workflow, bootstrap is not feasible. Either go fix the substrate (capture what's missing in production going forward, then wait for enough volume) or shift directly to Part III with an instrumented agent.

## Step 4 — Reconstruct decision traces from historical data

For each historical decision in the workflow, reconstruct the trace by joining the three substrate layers:

1. **Snapshot the input state.** From the systems of record, reconstruct what the inputs *would have looked like* at the moment of the decision. This is a point-in-time query — be careful that current-state queries don't leak future information.
2. **Bind rationale to the transition.** Identify the slice of the unstructured source (Slack thread, meeting clip, comment block) that explains this transition. Typical linkage signals: timing windows around the transition, ID mentions, named-entity overlap, channel membership matching the actors. Persist the rationale (raw text + extracted summary) alongside the action event.
3. **Bind outcome to the workflow exit state.** Connect the workflow's final state to the downstream impact through the outcome channel — typically via ID propagation (PR ID → incident ID), temporal proximity (deploy → next-24h SLO breach), or explicit postmortem references.

This is what was earlier called **Mode 1 — extraction from existing data**. It is lossy in three named ways that must be acknowledged in the resulting CG:

- **Lossy linkage between action and rationale.** The transition-to-rationale binding is probabilistic and often biased: decisions made in archived channels are over-represented; decisions made in DMs, in-person, or in ephemeral channels are systematically missing.
- **Stated vs operative rationale.** Even when extraction succeeds, the rationale captured is what was *said*, not necessarily what *drove* the decision. The model trained on it learns the stated logic.
- **Outcome attribution loss.** Linking workflow exit to downstream impact is itself a join inference; multi-cause outcomes (an incident caused by two interacting PRs) are difficult to attribute cleanly; some bad outcomes never surface as incidents and are learned as "fine."

The bootstrap CG inherits all three losses. They are not bugs in the process — they are properties of the substrate. The right response is to *quantify* them (what fraction of transitions have bound rationale; what fraction of exits have bound outcomes; what's the per-bind confidence) and surface those numbers wherever the CG is queried.

### Bootstrap-readiness checklist

The workflow is ready to produce a bootstrap trace corpus if and only if:

- A system of record captures the state transitions of the workflow.
- An unstructured source plausibly contains the rationale for those transitions.
- A linkage scheme can reliably bind a non-trivial fraction of transitions to rationale fragments.
- A downstream-impact channel exists and is joinable to workflow exit states.

If any line fails, do not start bootstrap — close the substrate gap first, or shift to Part III.

## Steps 5–10 — Graph materialization and learning over the reconstructed corpus

*(To be written as each step is executed. The high-level shape:)*

- **Step 5 — Materialize the [[symbolic-graph]].** Convert the reconstructed traces into typed nodes and typed edges (`user`, `file`, `issue`, `pr`, `label` × `authored`, `reviewed`, `commented`, `merged`, `touches`, `links_to`, …). Persist as a queryable graph.
- **Step 6 — Generate the walk corpus.** Combine natural per-decision trajectories with biased random walks (BFS for homophily, DFS for structural equivalence) and metapath-constrained walks for typed semantics. Persist walks.
- **Step 7 — Train structural embeddings.** Run metapath2vec / node2vec / GraphSAGE over the walk corpus to produce per-node vectors. Sweep dim ∈ {64, 128, 256}; pick by validation.
- **Step 8 — Define and train the predictive heads.** Build the query interfaces the CG needs to support — precedent retrieval, role clustering, outcome posterior, link prediction — as concrete heads atop the embeddings.
- **Step 9 — Evaluate the bootstrap CG against the right baseline.** The honest baseline is whatever can be hand-engineered (popularity priors, simple aggregates, retrieval-only). If CG doesn't beat the baseline on a defined slice, the bootstrap result is "hand-engineered is enough for this workflow" — itself a publishable result. Do not paper over a negative result.
- **Step 10 — (Optional) Train the dynamics layer.** A small model mapping `(state_embedding, action) → outcome distribution` enables counterfactual queries. Two-tier: start with k-NN over `(state, action)` joint embeddings; train a learned head only if the retrieval-based answer is insufficient.

## Output of Part II

A queryable CG built from historical data, with all losses quantified — sufficient to support an agent built on top of it in Part III.
