# Part III — Expand the CG via agent instrumentation

Part III turns the CG from a one-shot artifact into a continuously-improving system. An agent built to **automate a workflow that sits at the intersection of the same SORs the CG was bootstrapped over** is placed at the execution layer; its actions are read from the bootstrap CG, its decisions are emitted as decision traces by construction, and those traces flow back into the CG. Each cycle increases the fidelity of the substrate the next agent decision reads from.

Prerequisites: Part II is complete — there is a usable CG, and the trace schema from Part I is locked.

## Outline

11. Design the agent's role and decision authority
12. Instrument the agent per the Mode 2 rulebook
13. Wire the read interface — how the agent queries the CG
14. Wire the write interface — how agent traces flow back into the CG
15. Maintain outcome attribution
16. Retrain and monitor drift over time

### Why this isn't circular

If the agent's traces only re-described what the agent did, building a CG over them would be self-modeling. It is not — for one specific reason: **outcomes are external truth.** The agent emits `(state, action, reasoning)` at decision time; the world emits the outcome later, through a channel the agent did not control. The CG's job is to bind these two streams across many decisions and turn the joint distribution into a queryable model of what tends to lead to what.

So the loop has two distinct flows: the agent contributes the *action half* of every trace; the world contributes the *outcome half*; the CG is what joins them and feeds the resulting pattern back to the next agent decision.

---

## Step 11 — Design the agent's role and decision authority

Before instrumentation, pin down what the agent is allowed to decide:

- Which decisions in the workflow does the agent make autonomously?
- Which does it propose with a human in the loop?
- Which remain entirely human-made (overrides, escalations, meta-decisions)?

This boundary determines the CG's coverage. The CG built from agent traces will be source of truth *for the decisions the agent makes*, and silent on the rest. If the agent only handles labeling, the CG models labeling — it does not model shipping. Set expectations accordingly.

There is also a behavioral question: does the agent decide the way humans did, or differently? If differently (different criteria, finer granularity, faster), the resulting CG is a model of *the agent's workflow*, which may have replaced rather than reproduced the human workflow. Mode 2 traces remain valid decision traces either way, but the CG built on them is no longer interchangeable with a CG built from pre-cutover human traces.

## Step 12 — Instrument the agent per the Mode 2 rulebook

For every decision the agent makes, the instrumentation must satisfy three pieces — this is the rulebook. Get all three right and agent telemetry *is* a stream of decision traces by construction:

1. **Input state at decision time.** Whatever the agent read in order to act — prompt, tool-context, retrieved documents, queried records — must be persisted as the state snapshot bound to the decision event. The agent had to read it to act, so this is trivially recordable; the rule is that it must actually be saved alongside the action, not lost when the next step runs.
2. **Action + reasoning per transition.** Each step the agent takes (tool call, decision branch, output) must be emitted with the reasoning the agent used to choose it. Modern agent frameworks emit this natively as structured CoT or tool-call rationales; the rule is that the rationale must travel *with* the action as one event, not as a parallel log that has to be re-joined later.
3. **Outcome with feedback, joined back via a stable identifier.** The agent emits its action at execution time; the world emits the outcome later, through a different channel (prod metrics, customer signal, downstream agent steps, business outcome). The agent must stamp every action with a stable join key — request ID, ticket ID, customer ID, deployment ID — that the outcome channel preserves, so the outcome can be bound back to the action that caused it.

If (3) is missing the agent emits a beautifully shaped half-trace that still cannot train a CG. **Mode 2 dissolves the input/reasoning extraction problem; it does not automatically dissolve the outcome-attribution problem.** Outcome linkage in Mode 2 is cleaner than in Mode 1 (the join key was emitted by design rather than reconstructed), but the join itself still has to happen, and the semantic question of "did *this* PR cause *this* incident" still has to be answered by a downstream RCA pipeline.

### Mode 2 readiness checklist

The workflow is ready to emit Mode 2 decision traces if and only if:

- Every agent action persists the input state it read.
- Every agent action persists the reasoning it used, as part of the same event.
- Every agent action stamps a stable join key that propagates into the outcome channel.
- An outcome channel exists and is being captured (not just emitted).
- Feedback from the outcome channel is bound back to the originating action via the join key.

## Step 13 — Wire the read interface (CG → agent)

The agent needs structured queries against the CG it inherited from Part II. The minimum useful set of read interfaces:

| Query | What the agent gets back | What the agent does with it |
|---|---|---|
| Precedent retrieval | Top-k historical decisions whose state is nearest the current state in embedding space, with their actions and outcomes | Anchor the decision in concrete prior cases rather than abstract reasoning |
| Outcome posterior | `P(outcome \| current_state, proposed_action)` derived from the dynamics layer or from the empirical distribution over nearest neighbors | Decide whether to take the action, request human input, or try an alternative |
| Counterfactual | `P(outcome \| current_state, alternative_action)` for each candidate action | Compare options before committing |
| Routing / mention | Ranked candidates among workflow participants for a relational query (who should review, who should be mentioned, who should be assigned) | Compose human-in-the-loop steps |
| Role / structural similarity | Embedding-space neighbors of an entity, with confidence | Find analogous entities when the literal one has no history |

These interfaces are what the CG actually *is* from the agent's perspective. The graph, the embeddings, the dynamics layer are implementation; the read interface is the contract. Define it before wiring the writes.

## Step 14 — Wire the write interface (agent → CG)

Each agent decision emits a trace event into the CG's ingestion pipeline. Two design choices that need to be made up front:

1. **Streaming vs batched ingestion.** Streaming means the CG sees agent decisions in near-real time; useful when subsequent decisions in the same workflow may benefit from the immediate prior one (intra-workflow learning). Batched means decisions are ingested in periodic rebuilds; cheaper but introduces lag.
2. **Embedding update strategy.** Do you retrain embeddings from scratch periodically (clean, slow, expensive), or do you support incremental updates that adjust only the affected nodes (fast, noisier)? Both are valid; the choice depends on how fast the corpus is growing relative to retraining cost.

Whatever the choice, the trace events written by the agent must conform to the same schema produced in Step 2 — the same trace shape that the bootstrap reconstruction targets. Mode 1 traces and Mode 2 traces are interchangeable inside the CG only if they share schema; that constraint flows backwards into how Step 2 is designed.

## Step 15 — Maintain outcome attribution

The outcome side is the one part of the loop that *does not* automatically improve when the agent goes live. Things that help:

- **Join keys propagated end-to-end.** The agent's stable identifier must travel into deploys, monitoring, customer support tickets, postmortems — every system where outcomes might land. Anywhere the key gets dropped, outcomes from beyond that point cannot be bound back.
- **Latent-outcome capture.** Some bad outcomes never become incidents (perf creep, error-rate drift, silent regressions). Without explicit instrumentation for these, the CG learns those actions as "fine" and over-recommends them. Adding latent signals (perf metrics, error budgets, customer satisfaction trends) as outcome channels closes part of this gap.
- **Postmortem discipline.** RCA quality is a ceiling on attribution quality. If a fraction of incidents never get root-caused, that fraction of outcomes never gets attached to any action.

These are organizational disciplines, not features of the CG. Part III's expansion is bounded above by the org's outcome-attribution maturity.

## Step 16 — Retrain and monitor drift over time

As the corpus grows with agent-emitted traces, two things to monitor:

- **Embedding drift.** Periodically retrain (or incrementally update) embeddings as the corpus changes. If the agent's behavior is similar to pre-cutover human behavior, drift is gradual and the bootstrap CG remains useful as a warm start. If the agent's behavior is different, embeddings will shift; old precedents become less representative.
- **Behavioral drift between Mode 1 and Mode 2 segments.** If the agent decides differently than humans did, queries that mix pre- and post-cutover traces will give muddled answers. Either tag traces by mode and weight or filter accordingly, or accept that the CG models the agent's regime, not the pre-cutover regime.

When the agent's traces dominate the corpus, the CG effectively *becomes* a model of the agent's workflow as the agent has shaped it. This is fine, as long as it's acknowledged. The CG is no longer a model of "how this work was done historically"; it is a model of "how this work is done now, by us-plus-the-agent."

## Output of Part III

A CG that grows in fidelity as the instrumented agent makes decisions and outcomes are bound back to them.
