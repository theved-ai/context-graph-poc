# context-graph-poc

Research notes and a proof of concept for Context Graphs: learning from decision traces. The PoC targets community-member mention routing on issues and PRs in `langchain-ai/langgraph`.

## What is a Context Graph

Infrastructure for building a world model of a recurring workflow from its decision traces, supporting precedent retrieval, role prediction, simulation and counterfactual reasoning. A decision trace records the initial state, each action with its reasoning, and the real-world outcome; the reasoning is what separates it from an activity log.

It is built on top of systems of record, joining the transitions, rationale and outcomes that live in different ones. For depth, see [`cg_from_scratch/`](cg_from_scratch/how_build_cg_from_scratch.md).

## Why

Most software records what happened, not why: the reasoning behind decisions is scattered or never captured.

This project is dedicated to experimenting with the concept explained in Foundation Capital's [Context Graphs: AI's Trillion-Dollar Opportunity](https://foundationcapital.com/ideas/context-graphs-ais-trillion-dollar-opportunity). The first step was to find an open-source workflow that genuinely needs a Context Graph, rather than an LLM, RAG or a vector DB. The one selected: for a new issue or PR, which community member should be mentioned to move it forward, based on past engagement patterns.

## Layout

- `cg_from_scratch/` - guide to building a context graph, with glossary
- `research/` - concept, eligibility framework and use-case audit (start at its `README.md`)
- `cg/` - Python package
- `alembic/` - database migrations
- `tests/`, `notebooks/` - tests and notebooks

## Setup

Requires Python 3.11+, [uv](https://docs.astral.sh/uv/) and Docker (for Postgres 16).

```sh
uv sync --extra dev
cp env.example.txt .env    # only if .env does not exist; then fill in values
docker compose up -d
```

## Run

Database migrations run automatically on each `cg` command (skip with `cg --skip-migrate <command>`).

```sh
uv run cg pull                   # fetch GitHub data (--max-issues N for a smoke run)
uv run cg build                  # assemble decision traces (--no-llm to skip the LLM)
uv run cg validate
uv run cg predict --issue <number>
uv run cg evaluate               # --ablate for ablation
uv run pytest
```

## Environment variables

Set in `.env`:

- `GITHUB_TOKEN`
- `PG_DSN`
- `OPENROUTER_API_KEY`
- `OPENROUTER_MODEL`
- `LOG_FORMAT`
- `LOG_LEVEL`

Optional: `CG_DATA_DIR`, `CG_EXTERNAL_LABELS`, `CG_INTERNAL_LABELS`.
