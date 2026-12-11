# OSS Use-Case Audit Against the Eligibility Framework

This document audits every candidate OSS workflow decision against the six prerequisites from `02_eligibility_framework.md`. For each candidate it states the proposed use case, runs through the filters, compares against LLM / RAG / vector-DB alternatives, and gives a verdict. The single surviving use case is then justified in detail at the end.

## Substrate: `langchain-ai/langgraph`

Chosen as the OSS PoC substrate because:

- **Real scale:** 1,575 issues (1,017 closed), 4,998 PRs (3,725 merged), 55 labels, 100+ contributors
- **Clean issue↔PR linking** via `Fixes #` / `Closes #` conventions
- **Multi-package structure** under `libs/` (a free validation target for structural clustering — if embeddings work, sub-package boundaries should emerge without supervision)
- **Active reviewer culture** with a defined community-member group, so review/merge events carry strong signal
- **Mid-size** — enough trajectory data for embedding training, not so much that ingestion is impractical for a PoC

Caveat: the broader question — "is OSS substrate even thick enough for the CG concept?" — is answered honestly by this audit. The answer is *yes, but narrowly*. The strongest enterprise CG use cases (deploy outcomes, deal desks, exception approvals) have richer outcome signals than OSS. OSS works for the PoC because one use case clears all the prerequisites; we should not overclaim.

## How to read each candidate

For each candidate, the table format is:

```
Description: what the decision is
Prereq check: pass/fail per prerequisite with brief reasoning
Alternative (LLM / RAG / Vector DB) coverage: what a simpler tool can do
Verdict: ELIGIBLE / WEAK / NOT ELIGIBLE
```

---

## Candidate 1 — Outcome prediction (will this PR merge / get reverted / cause a regression?)

**Description:** Given a new PR (files, author, label, day, etc.), predict the distribution over `{merged_stable, merged_reverted, merged_caused_regression, closed_unmerged}`.

| Prereq | Status | Reasoning |
|---|---|---|
| 1. Repeated | ✓ | Thousands of PR events |
| 2. Input observable | partial | Structural inputs visible; **diff content is not — and it dominates the prediction** |
| 3. Reasoning observable | weak | "Why did this PR cause a regression" lives in the code itself, not in structural signals |
| 4. Outcome observable | partial | Reverts + regression-link mining give a lossy signal |
| 5. Joint-distribution | partial | Some structural signal but diff-level features matter more |
| 6. Volume | ✓ | |
| 7. LLM gap | ✗ | An LLM reading the diff predicts outage risk far better than any structural prior |

**Alternative coverage:** an LLM with diff-level analysis is the dominant solution. CG could provide a weak base-rate prior, but pretending it's the predictor is misleading.

**Verdict: NOT ELIGIBLE as standalone CG use case.** CG can supplement an LLM diff classifier with a weak prior, but the headline claim "CG predicts outages" overreaches what the data supports. Failed on (3), (7); weak on (2), (5).

---

## Candidate 2 — Review cycle prediction

**Description:** Predict how many review rounds a PR will require before merge.

| Prereq | Status | Reasoning |
|---|---|---|
| 1. Repeated | ✓ | |
| 2. Input observable | ✓ | |
| 3. Reasoning observable | weak | Cycles depend on code quality of diff (off-graph), not just structural shape |
| 4. Outcome observable | ✓ | Cycle count is in the data |
| 5. Joint-distribution | weak | Mostly a function of diff complexity |
| 6. Volume | ✓ | |
| 7. LLM gap | ✗ | An LLM reading the diff predicts complexity; CG adds little |

**Verdict: NOT ELIGIBLE.** Failed on (7), weak on (3), (5). Also: even if the prediction worked, the *application value* to the author is marginal — they already roughly know how long their PR will take.

---

## Candidate 3 — Counterfactual on identity/relational variables (author, reviewer, day, label)

**Description:** Given a PR, simulate `Δ outcome` if the author class / reviewer / day / label were swapped.

| Prereq | Status | Reasoning |
|---|---|---|
| 1. Repeated | ✓ | |
| 2. Input observable | partial | Same diff-content gap as Candidate 1 |
| 3. Reasoning observable | partial | |
| 4. Outcome observable | partial | Same as Candidate 1 |
| 5. Joint-distribution | ✓ | This is the CG sweet spot in principle |
| 6. Volume | ✓ | |
| 7. LLM gap | ✓ | LLM cannot compute joint historical distributions |

**Application-value check:** even if the counterfactual is computable, what does the user *do* with the answer? "Outcomes are 12% worse on Fridays" doesn't change author behavior in a meaningful way. "If the reviewer were X instead of Y, P(merge in 1 cycle) is higher" is marginally actionable but largely superseded by CODEOWNERS-driven routing.

**Verdict: NOT ELIGIBLE.** Passes prerequisites but **fails the application-value test** — answers aren't actionable for the end user. Useful for fairness/load audits internally, not a headline CG demo.

---

## Candidate 4 — Auto-labeling

**Description:** Given an opened issue or PR, suggest labels.

| Prereq | Status | Reasoning |
|---|---|---|
| 5. Joint-distribution | ✗ | It's `f(issue text) → label`, single-entity |
| 7. LLM gap | ✗ | LLM with the project's label taxonomy nails this |

**Verdict: NOT ELIGIBLE.** Failed on (5), (7). LLM is the right tool.

---

## Candidate 5 — Triage classification (close as wontfix / out-of-scope / needs-info)

**Description:** Given an opened issue, predict whether maintainers will close it as wontfix or similar.

| Prereq | Status | Reasoning |
|---|---|---|
| 1. Repeated | ✓ | |
| 2. Input observable | partial | Issue text + maintainer policy are inputs; policy lives in CONTRIBUTING.md not structural data |
| 3. Reasoning observable | ✗ | Triage reasoning often lives in maintainer heads or Slack, not in the close comment |
| 4. Outcome observable | weak | No follow-up signal once an issue is closed |
| 7. LLM gap | ✗ | LLM with project scope doc + recent triage examples does this well |

**Verdict: NOT ELIGIBLE.** Failed on (3), (7). RAG over CONTRIBUTING.md + recent triage history is sufficient.

---

## Candidate 6 — Duplicate detection / classification

**Description:** Given an opened issue, detect whether it's a duplicate of an existing issue.

| Prereq | Status | Reasoning |
|---|---|---|
| 1. Repeated | ✓ | |
| 2. Input observable | ✓ | |
| 3. Reasoning observable | ✗ | **Maintainers flag duplicates based on symptom/root-cause match — content-level features. Structural similarity (same files, labels) is neither necessary nor sufficient.** |
| 5. Joint-distribution | partial | Structure can augment but doesn't drive the call |
| 7. LLM gap | ✗ | Semantic text similarity over issue descriptions covers the dominant signal |

**Critical observation:** the past data we have (`duplicate-of #N` events) captures the *action* (the flag) and the *parties* (which two issues) — but not the *reasoning* (the maintainer's symptom-comparison judgment). Learning from these events teaches the model that two issues with structural feature X were declared duplicates — but X was not the basis for the judgment. **The CG would learn spurious correlations.**

**Verdict: NOT ELIGIBLE as standalone CG.** Failed on (3), (7). Right tool: text-similarity (RAG / vector DB) as primary, with structural similarity as optional thresholded augmentation for the small set of cases where text differs but reproduction context matches.

---

## Candidate 7 — Good-first-issue tagging

**Description:** Identify which open issues should be tagged as suitable for newcomers.

| Prereq | Status | Reasoning |
|---|---|---|
| 3. Reasoning observable | partial | Judgment based on issue complexity — readable from text |
| 5. Joint-distribution | weak | |
| 6. Volume | low | Few such taggings per repo |
| 7. LLM gap | ✗ | LLM reads issue text and judges complexity |

**Verdict: NOT ELIGIBLE.** Failed on (7), weak on (5), low on (6).

---

## Candidate 8 — Backport decision ("should this be ported to v1?")

**Description:** Given a fix PR, predict whether maintainers will backport it to an older release line.

| Prereq | Status | Reasoning |
|---|---|---|
| 3. Reasoning observable | ✗ | Backport decisions are made in release-planning meetings / Slack, not on GitHub |
| 6. Volume | low | Few backports per year in most repos |

**Verdict: NOT ELIGIBLE.** Failed on (3), (6). The *action* (backport PR) appears in GitHub but the *deliberation* (which fixes were considered, why this one was chosen) is invisible.

---

## Candidate 9 — Release inclusion

**Description:** Predict which open PRs will make it into the next release.

| Prereq | Status | Reasoning |
|---|---|---|
| 3. Reasoning observable | ✗ | Release planning happens off-GitHub |
| 4. Outcome observable | partial | Release notes show what shipped, not what was deferred and why |

**Verdict: NOT ELIGIBLE.** Same failure mode as backport.

---

## Candidate 10 — Maintainer election / commit-bit grant

**Description:** Predict who will be promoted to community member.

| Prereq | Status | Reasoning |
|---|---|---|
| 1. Repeated | ✗ | Happens rarely |
| 3. Reasoning observable | ✗ | Discussion is usually private |
| 6. Volume | ✗ | Not enough events |

**Verdict: NOT ELIGIBLE.** Failed on (1), (3), (6).

---

## Candidate 11 — RFC / design decisions

**Description:** Predict outcomes of major design discussions in GitHub Discussions.

| Prereq | Status | Reasoning |
|---|---|---|
| 1. Repeated | weak | Few major RFCs per year |
| 3. Reasoning observable | partial | Discussion thread is visible, resolution often isn't |
| 4. Outcome observable | weak | Long-tail downstream effects |
| 6. Volume | low | |

**Verdict: NOT ELIGIBLE.** Multiple failures; one-off-decision class.

---

## Candidate 12 — Cross-PR coordination ("hold #87 until #93 lands")

**Description:** Detect/predict coordination decisions between PRs.

| Prereq | Status | Reasoning |
|---|---|---|
| 3. Reasoning observable | ✗ | Usually verbal/Slack |

**Verdict: NOT ELIGIBLE.** Failed on (3).

---

## Candidate 13 — Open-issue clustering (find issues sharing a root cause)

**Description:** Cluster currently-open issues by likely shared underlying bug.

| Prereq | Status | Reasoning |
|---|---|---|
| 1. Repeated | ✓ | |
| 5. Joint-distribution | partial | Some structural signal beyond text |
| 7. LLM gap | weak | LLM clustering on issue text covers ~80% of cases; CG adds ~20% (different vocabulary, same structure) |

**Verdict: WEAK — NOT HEADLINE.** Marginal CG value. RAG / LLM clustering does most of the work. Worth keeping as a Prop A byproduct but not a primary use case.

---

## Candidate 14 — Role clustering as "fragility detection"

**Description:** Cluster files by structural role and flag the "dangerous" cluster.

| Prereq | Status | Reasoning |
|---|---|---|
| 4. Outcome observable | ✗ for the "fragile" label | "Dangerous" requires post-merge failure signal; without revert/regression mining, "fragile" is a guess |
| 5. Joint-distribution | ✓ for topology |

**Verdict: NOT ELIGIBLE for prescriptive claims.** Acceptable as **descriptive topology** (centrality, co-touch density, bus-factor) — but those aren't decision support, they're analytics. This is a pure Prop A use case.

---

## Candidate 15 — Onboarding-path generation (structural analog files to learn)

**Description:** Suggest files a new contributor should study to learn an area, based on structural analog files in other areas the contributor knows.

| Prereq | Status | Reasoning |
|---|---|---|
| 1. Repeated | N/A | Not a decision class — there's no past "onboarding decisions" corpus |
| 3. Reasoning observable | N/A | |

**Verdict: NOT ELIGIBLE as a decision.** Pure Prop A use case — useful structural lookup, but doesn't instantiate the "precedent-driven decision" framing of Prop B.

---

## Candidate 16 — Maintenance-hotspot mapping

**Description:** Produce a topology map of which files/areas need attention based on activity patterns.

| Prereq | Status | Reasoning |
|---|---|---|
| Not a decision | | Analytic output, not decision support |

**Verdict: NOT ELIGIBLE as a decision.** Pure Prop A. Worthwhile byproduct of the L1+L2 layers; not a defense of building a CG.

---

## Candidate 17 — Author-expertise routing for help requests

**Description:** Given a newcomer's question about file X, suggest which contributor to ask.

| Prereq | Status | Reasoning |
|---|---|---|
| 1. Repeated | ✓ | |
| 3. Reasoning observable | ✓ (implicit) | Past help-giving actions encode expertise |
| 4. Outcome observable | weak | Did the asked person respond? Hard to attribute |
| 5. Joint-distribution | ✓ | |
| 7. LLM gap | partial | Some signal recoverable from RAG over past issues; joint distribution unique to CG |

**Verdict: WEAK / OVERLAPS WITH 18.** Genuine CG mechanism but the "decision" being supported (who to ask) is closer to a directory lookup enriched by activity patterns than to a precedent-citing judgment. Collapse with the next candidate.

---

## Candidate 18 — Reviewer recommendation beyond CODEOWNERS

**Description:** Recommend reviewers for a new PR using joint historical patterns beyond formal ownership.

| Prereq | Status | Reasoning |
|---|---|---|
| 1. Repeated | ✓ | |
| 2. Input observable | ✓ | |
| 3. Reasoning observable | ✓ (implicit) | Past review actions are implicit expertise signals |
| 4. Outcome observable | partial | Did review happen, was it useful, did PR merge cleanly |
| 5. Joint-distribution | ✓ | Reviewer × author × file × label × time |
| 6. Volume | ✓ | |
| 7. LLM gap | ✓ | CODEOWNERS covers ownership only — joint patterns are CG-unique |

**Note:** this candidate is essentially the same as Candidate 19 (mention/engagement routing) framed slightly differently. Candidate 19 generalizes it.

**Verdict: ELIGIBLE — folds into Candidate 19.**

---

## Candidate 19 — Community-member mention / engagement routing  **← SELECTED**

**Description:** For a new issue or PR, recommend which community member should be **mentioned to move it forward** — based on accumulated implicit-expertise signals from past engagement patterns (reviews, merges, triage closures, mentions, responses).

The decision is real and frequent in OSS: external contributors and casual issue-openers routinely need a community member's attention to unblock progress (review, merge authority, area expertise). Without the right mention, issues and PRs stall. With the wrong mention, the community member ignores or redirects.

### Filter check

| Prereq | Status | Reasoning |
|---|---|---|
| 1. Repeated | ✓ | Mentions and engagement events occur on thousands of issues and PRs |
| 2. Input observable | ✓ | Files touched / topic, label state, author class (external vs community-member), current participants, age — all in GitHub data |
| 3. Reasoning observable | ✓ (implicit) | **The implicit signal is dense:** past merges by member X on file F implicitly assert "X has authority + topical fit for F"; past review comments by X assert engagement; past mentions of X by other community members assert recognized expertise; past responses by X to similar mentions assert availability and willingness |
| 4. Outcome observable | ✓ | Did the mentioned person engage within N days? Did engagement lead to a state transition (PR merged, issue resolved, review submitted)? Did someone else have to be re-mentioned because the first didn't respond? |
| 5. Joint-distribution | ✓ | The right answer depends on `member × file × label × author_class × current_state × time` — irreducibly joint over multiple typed entities |
| 6. Volume | ✓ | Across 4998 PRs + 1575 issues, thousands of mention/engagement events |
| 7. LLM gap | ✓ | LLM-on-current-case has no access to joint historical distributions; CODEOWNERS captures only one dimension (formal ownership) — the rest of the signal (informal expertise, responsiveness, recent activity, joint patterns) is invisible to it |

**All seven prerequisites pass.**

### Why LLM / RAG / Vector DB cannot solve this — point by point

| Alternative | What it tries to do | Why it falls short |
|---|---|---|
| **LLM-on-current-case** | Read the PR/issue, suggest a maintainer from project context | No access to per-contributor history; can't aggregate "X has reviewed 47 PRs touching this file" |
| **CODEOWNERS lookup** | Map files to owners | Captures only one signal (formal ownership). Misses informal expertise, responsiveness, recent activity, joint patterns, author–reviewer affinity |
| **RAG over PR/issue history** | Retrieve textually similar past PRs and read off who reviewed them | Retrieves *individual* past cases; cannot compute the aggregate joint distribution `P(member is right | features)`. Also: text similarity is the wrong retrieval axis — we want *structurally* similar past cases |
| **Vector DB over contributor profiles** | Embed contributors as vectors based on bio/README | Static profile vs dynamic engagement pattern; misses time-decay and recent activity |
| **Static "reviewer expertise" classifier** | Train a per-contributor classifier on file-touches | Treats each (member, file) pair independently; can't capture joint patterns like "for breaking-change PRs touching this area, X and Y always review jointly" |

The CG-unique value is computing **`P(member m should be mentioned | new_case_features)` as a joint posterior over the typed graph**, with the kernel given by structural-embedding similarity to past engagement trajectories. No simpler tool produces the same answer.

### Why this satisfies Prop B (precedent-driven decision), not just Prop A

The decision is precedent-citing: every mention is implicitly an act of saying "the structurally similar past cases were unblocked by mentioning a community member with this engagement signature." Past mentions and their outcomes are the precedent corpus. The model can be inspected: for any recommendation, it can return the K most similar past engagement events that drove the prediction — a real precedent citation, not a black-box output.

This is what distinguishes it from the Prop-A-only candidates (role clustering, onboarding paths, hotspot maps) which produce useful structural descriptions but don't support a specific precedent-citing decision.

### Validation approach

Hold out the last N% of issues and PRs by `created_at`. For each held-out case where a community member was eventually mentioned (or self-engaged within N days), check whether the model's top-K recommendation includes the actual engager. Metric: Precision@5, MRR. Sanity-check: predictions should respect sub-package boundaries (members historically active in `libs/checkpoint/` predicted for issues touching `libs/checkpoint/` files).

### What this use case is NOT

- It is **not** a code-review-quality predictor (that would require diff content; failed Candidate 1)
- It is **not** a CODEOWNERS replacement (it augments, not replaces)
- It is **not** a global "community structure" map (that's Prop A — useful byproduct, not the decision)
- It is **not** a one-shot bot that can run without a human in the loop — the recommendation is decision support; a community member or triage bot decides whether to act on it

---

## Summary table — all candidates

| # | Use case | Verdict | Primary failure |
|---|---|---|---|
| 1 | Outcome prediction | Not eligible | Diff-content dominates (3, 7) |
| 2 | Cycle prediction | Not eligible | LLM-on-diff covers it (7) |
| 3 | Identity counterfactual | Not eligible | Low actionability for end user |
| 4 | Auto-labeling | Not eligible | Single-entity, LLM covers (5, 7) |
| 5 | Triage classification | Not eligible | Reasoning off-platform (3, 7) |
| 6 | Duplicate detection | Not eligible | Reasoning is content, not structural (3, 7) |
| 7 | Good-first-issue tagging | Not eligible | LLM-on-text covers (7) |
| 8 | Backport decision | Not eligible | Off-platform reasoning (3, 6) |
| 9 | Release inclusion | Not eligible | Off-platform (3) |
| 10 | Maintainer election | Not eligible | Off-platform, low volume (1, 3, 6) |
| 11 | RFC decisions | Not eligible | Off-platform resolution (3) |
| 12 | Cross-PR coordination | Not eligible | Verbal (3) |
| 13 | Open-issue clustering | Weak — not headline | Marginal CG value over LLM clustering |
| 14 | Role clustering as fragility detection | Not eligible (prescriptive) / Prop A only | No outcome signal for "dangerous" (4) |
| 15 | Onboarding path generation | Not a decision / Prop A | Not a precedent-driven decision |
| 16 | Hotspot mapping | Not a decision / Prop A | Analytic, not decision support |
| 17 | Author-expertise routing | Folds into #19 | |
| 18 | Reviewer recommendation | Folds into #19 | |
| **19** | **Community-member mention/engagement routing** | **ELIGIBLE — SELECTED** | passes all prerequisites |

## Final landing

The PoC implementation should target **Candidate 19 — community-member mention/engagement routing** as the singular Prop B use case it claims to solve. Other capabilities the same CG infrastructure can produce (role clustering for hotspot mapping, structural analogs for onboarding paths) are valuable Prop A byproducts and worth surfacing in demos, but they should be framed as such — not as evidence that CG is necessary infrastructure for them.

The headline claim of the PoC should be:

> *"Given a new issue or PR in `langchain-ai/langgraph`, predict the community member whose engagement is most likely to unblock it — using a joint posterior over file × label × author-class × current-state × member-history, learned from accumulated implicit-expertise signals across thousands of past engagement trajectories. No simpler tool (CODEOWNERS lookup, LLM-on-current-case, RAG over PR history, semantic vector search) produces a comparable answer because each captures only one dimension of the joint distribution."*

This is a defensible, narrow, end-to-end CG demonstration. Every layer of the architecture (L1 symbolic graph, L2 structural embeddings, L3 outcome-grounded retrieval and posterior calculation) is doing real work. Every prerequisite of the eligibility framework is satisfied. The claim survives critical scrutiny.

The original PoC plan at `poc/context_graph_poc_plan.md` was written before this filtering exercise and includes use cases that the audit has now ruled out (outcome prediction, identity counterfactuals, reviewer prediction framed too generally). When implementation begins, the plan will need to be re-aligned to center on Candidate 19, with Prop A byproducts surfaced as bonus capabilities.
