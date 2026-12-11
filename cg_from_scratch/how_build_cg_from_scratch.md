# How to Build a Context Graph from Scratch

A first-principles guide. Terms used throughout are defined in `glossary.md`.

## Where a CG lives

A Context Graph is built **at the intersection of systems of record (SORs), on top of them** — never inside any single one. State transitions live in one SOR, the rationale lives in another, and outcomes land in a third. The CG is the join across them. If a workflow lives entirely inside one SOR, that SOR's native reporting will outperform a CG.

Two corollaries shape the rest of this guide:

- **Bootstrap is the act of joining each SOR's historical data into a single trace corpus.** (Part II)
- **Expansion happens when an agent automating a workflow at that same intersection emits new traces back into the CG.** (Part III)

## Three parts

Building a Context Graph splits into three parts that must be done in order. Each lives in its own file:

- **[Part I — Foundations](part_1_foundations.md).** Decide whether the workflow even deserves a CG, and define the shape of the trace.
- **[Part II — Bootstrap the CG](part_2_bootstrap.md).** Build an initial CG from whatever historical data exists across the SORs. No agent is in the loop yet; [[decision-trace]]s are reconstructed retrospectively from existing records.
- **[Part III — Expand the CG via agent instrumentation](part_3_expand.md).** Put an agent at the execution layer, instrument it so its traces are decision traces by construction, and route those traces back into the CG so it grows in fidelity over time.

Bootstrap and expansion are different operations with different failure modes — they share a target (the same CG) and a schema (locked in Part I), but not a method. Both are planned separately.

## Outline at a glance

**Part I — Foundations**

1. Verify the workflow is CG-eligible
2. Define the decision unit and the trace shape

**Part II — Bootstrap the CG (no agent yet)**

3. Identify the historical data substrate
4. Reconstruct decision traces from historical data
5. Materialize the symbolic graph
6. Generate the trajectory corpus (walks)
7. Train structural embeddings
8. Define and train the predictive heads
9. Evaluate the bootstrap CG against the right baseline
10. (Optional) Train a dynamics layer for counterfactuals

**Part III — Expand the CG via agent instrumentation**

11. Design the agent's role and decision authority
12. Instrument the agent per the Mode 2 rulebook
13. Wire the read interface — how the agent queries the CG
14. Wire the write interface — how agent traces flow back into the CG
15. Maintain outcome attribution
16. Retrain and monitor drift over time

## Output

- End of Part II: a usable CG built from historical data, with all losses quantified.
- End of Part III: a CG that grows in fidelity as the instrumented agent makes decisions and outcomes are bound back to them.

Both phases share Part I's foundations.
