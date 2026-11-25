# Project Rules (persistent instructions)

## Stack constraints

- **Language:** Python (3.12+)
- **Package manager:** UV — use `uv add`, `uv run`, `uv sync`. Never use pip/pip-tools/poetry directly.
- **Formatter & linter:** ruff — single tool for both formatting and linting.
- **Web framework:** FastAPI
- **HTTP client:** httpx (use `httpx.AsyncClient` for all external HTTP requests; no `requests`)

## Mandatory workflow after every code change

After each change to the code, the agent **must** run:

```bash
uv run ruff format .
uv run ruff check .
```

and fix **all** reported warnings/errors before finishing the task. Do not leave lint issues unresolved.

## Additional conventions

- Run the app and scripts via `uv run ...`, not bare `python`.
- Dependencies are declared in `pyproject.toml` and locked by UV (`uv.lock`).
- Configuration/secrets belong in `.env` (never commit real secrets).
- Prefer Pydantic models for request validation and response normalization.
