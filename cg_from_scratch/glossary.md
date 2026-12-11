# Context Graph Glossary

Tight operational definitions. Terms are ordered so that each definition uses only terms defined above it.

---

## Decision Trace

A record of one workflow instance, consisting of three parts:

1. **Initial state** — the state at which the workflow began.
2. **Sequence of state transitions** — each transition stores the action taken and the reasoning behind it. Reasoning may be explicit (a written rationale, a comment, a justification field) or implicit (encoded in the action itself, where the choice of action reveals the underlying judgment).
3. **Outcome** — the downstream impact the workflow produced in the real world, which often becomes visible only after the workflow has formally completed.

The decision-making process and its real-world impact are different things; a complete trace captures both. The presence of per-transition reasoning is what distinguishes a decision trace from an activity log.

**Example — PR review:**
- Transitions: `pr_opened → reviewer_assigned → review_cycle_started → review_cycle_ended → pr_merged`. Reasoning per transition: who was picked as reviewer and on what basis; what changes were requested and why; the verdict (approve / request changes).
- Outcome: production behavior of the merged code — stable / incident traced back to this PR / silent regression discovered later.

The merge is the end of the *process*; the prod behavior is the *impact*. Both belong to the trace.

---

## Typed Multigraph

The graph **data structure** in which nodes and edges carry types (e.g., node types `user`, `file`, `issue`; edge types `authored`, `reviewed`, `commented`), and multiple edges — of the same or different types — may exist between the same pair of nodes. A purely structural definition, independent of any specific domain.

---

## Symbolic Graph

The **explicit, named-entity representation** of a workflow, implemented as a [[typed-multigraph]] populated from a corpus of [[decision-trace]]s. Nodes are the workflow's entities (people, artifacts, files, labels, states); edges are the relationships and events between them.

Difference from [[typed-multigraph]]: a typed multigraph is the abstract data structure; a symbolic graph is what you get when you fill that data structure with a specific workflow's entities and events. The qualifier "symbolic" contrasts with vector/embedding representations of the same content — a symbolic graph deals in named entities and typed edges, not vectors.

---

## Context Graph (CG)

Infrastructure for building a world model of a recurring workflow from its [[decision-trace]]s. Its purpose is to answer queries of the form *posterior of a hypothesis given some evidence* — supporting precedent retrieval, role prediction, simulation, and counterfactual reasoning over the workflow it was trained on.
