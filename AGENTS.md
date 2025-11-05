# Repository Guidelines

## Project Structure & Module Organization
Core workflow logic lives in `workflow_stategraph.py` alongside supporting modules `agents.py`, `tools.py`, `prompts.py`, and `models.py`. Runtime assets created during executions are stored under `parsed/`, `schema/`, `extracted/`, and `uploads/`; keep sample fixtures in `docs/` intact for local smoke tests. The Streamlit wizard resides in `ui/app.py`, while the FastAPI surface is provided by `api.py` with configuration handled via `config.py` and `.env`.

## Build, Test, and Development Commands
- `pip install -r requirements.txt` – install LangChain/LangGraph pinned deps; run after editing `requirements.txt`.
- `python api.py` – launch the FastAPI service on `http://localhost:8000` with swagger under `/docs`.
- `cd ui && streamlit run app.py` – start the 4-step UI; use a separate terminal.
- `pytest` or `python -m pytest test_workflow.py -s` – execute the StateGraph workflow test against sample inputs.

## Coding Style & Naming Conventions
Target Python 3.10+, prefer type hints (see `ExtractionState` TypedDict) and keep modules import-safe. Follow PEP 8 with 4-space indentation, `snake_case` for functions/variables, and `PascalCase` for classes. Environment and config keys stay uppercase (`OPENAI_MODEL`), and keep docstrings/actionable comments focused on workflow intent.

## Testing Guidelines
Place new tests under the repository root as `test_*.py` or group them into a `tests/` package if coverage grows. Use pytest markers to isolate external-service calls and favor the fixtures in `docs/` to avoid leaking customer data. Include regression tests for schema evolution when modifying `workflow_stategraph.py` or `agents.py`.

## Commit & Pull Request Guidelines
Adopt Conventional Commits (`feat:`, `fix:`, `chore:`) with concise scopes, referencing ticket IDs when available. PRs should outline motivation, summarize workflow/UI impacts, list test evidence (`pytest`, manual UI steps), and attach UI screenshots when the Streamlit flow changes. Keep PRs focused on a single feature or fix; large refactors need a design note in the description.

## Security & Configuration Tips
Populate `.env` locally with OpenAI and LlamaParse keys; do not commit secrets or sampled keys. Validate that generated schema or extracted files under `schema/` and `extracted/` are scrubbed before sharing. When adding tools or agents, gate network calls through configuration flags so the API can run without optional credentials.

