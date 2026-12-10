# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## What this repository is

The Todo app used by the cloud computing labs: FastAPI backend + React/Vite client, with Google ADK 2.x AI features (auto-classify, daily briefing). It is its own git repository (a gitlink in the course repo above it). Docs are mostly Korean: `Project-Overview-KR.md` (features, Compose/KIND/GKE/Helm walkthroughs) and `Agent_활성화_동작구조.md` (request flow and ADK workflow internals) are the best deep dives.

`.env` is git-ignored and holds real keys; copy `.env.example` to create one. Never print or commit it.

## Commands

Backend (Python 3.14, uv), from `backend/`. Install from `requirements.txt` and always pass `--no-sync`: pytest and ruff are not in `pyproject.toml`, so a sync removes them.

```bash
uv venv && uv pip install -r requirements.txt
uv run --no-sync pytest -q
uv run --no-sync pytest -q spec/routes/test_getItems.py            # one file
uv run --no-sync pytest -q spec/routes/test_getItems.py -k <name>  # one test
uv run --no-sync ruff check <changed files>
uv run --no-sync uvicorn src.main:app --reload --port 3000
```

SQLite defaults to `/etc/todos`; set `SQLITE_DB_LOCATION` where that is not writable. `pytest.ini` sets `asyncio_mode = auto`.

Client (React 19, Vite 6, TypeScript), from `client/`:

```bash
npm ci
npm run dev            # proxies /api to 127.0.0.1:3000
npm run lint && npm run typecheck && npm run format-check
npm run build          # tsc -b, vite build, then copy-build.js copies dist/ into ../backend/src/static
```

Containers (from the repo root):

```bash
docker compose watch          # Traefik on localhost, client + backend dev containers, PostgreSQL, Adminer
docker build --target test .  # runs pytest inside the image
```

`compose.yaml` bind-mounts a gcloud ADC file into the backend and Compose refuses to start without it (override with `GCLOUD_ADC_FILE`).

## Architecture

- One FastAPI process (`backend/src/main.py`) serves the API and, when `backend/src/static/` exists, the built SPA. In dev, Traefik or the Vite proxy routes `/api` to the backend instead. Unlike the parent repo's description, `src/static/` build output **is committed here**, so `npm run build` produces a large diff; avoid including it in unrelated changes and don't edit it by hand.
- `src/persistence/__init__.py` picks PostgreSQL when `POSTGRES_HOST` or `POSTGRES_HOST_FILE` is set, otherwise SQLite, and re-exports the functions. A storage change goes into `sqlite.py`, `postgres.py` and that export list. Postgres code tolerates Kubernetes injecting `POSTGRES_PORT=tcp://...`.
- `src/routes/items.py` registers several routes both with and without the `/api` prefix (the unprefixed ones are hidden from the schema). Keep both when changing them.
- Request validation lives in `src/models.py` (`Category`, `Priority` are `Literal` types). In `ItemUpdate`, a `due_date`/`due_time` of `None` keeps the value and `""` clears it.
- `src/ai/`: `agent.py` selects the model and runs ADK graph workflows; `classifier.py` categorises new items; `planner.py` builds the briefing using read-only DB tools.
  - `AI_MODEL` picks Gemini or Claude (through LiteLLM). Without it, Google credentials win, then an Anthropic key. Keys can come from `*_API_KEY` or `*_API_KEY_FILE` (Secret mounts). `AI_ENABLED=false` turns AI off, as does having no credentials.
  - AI failures return `None` and must never break item CRUD.
  - `spec/ai/` runs the real ADK runtime with only the LLM replaced by `FakeLlm` (`conftest.py`). Do not make real model calls in tests.
  - Todo text is untrusted input to prompts: keep it as data, keep agent tools read-only, and verify model output against the DB.

## Deployment files

- Root-level manifests are applied directly with `kubectl`: `kind-*.yaml` for a local KIND cluster, `GKE-*.yaml` for GKE (Local, GitHub/GHCR and GCP Artifact Registry variants of the deployment). Check `kubectl config current-context` first, since kind and GKE contexts often coexist.
- `compose-prod-*.yml` are the inputs for Helm chart generation. `scripts/generate-chart.py`, `patch-service-type.py` and `sync_charts.py` (needs Katenary) write into a `charts/` directory that is not committed here; `sync_charts.py` rewrites chart templates to match the `kind-deployment-*`/`GKE-deployment-*` manifests, so edit the manifests, not generated charts.
- `kube-linter.exe` and `kubeconform.exe` are checked in for validating manifests (see `kube-linter-README-*.md`).
