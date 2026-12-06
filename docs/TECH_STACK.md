# Tech stack

The main technology choices for this repo: one line per choice, saying what it is and why
it was chosen, for example the language and framework of the frontend and of the backend,
the database, and where the app is hosted. The dependency files list every package, so
this file lists only the choices a change should not go against. The test, lint and format
tools are in `docs/agents/CHECKS.md`.

Update it in the same change that adds or replaces a choice.

## Choices

- Temporal as the durable execution engine. It keeps each run's history, its timer and
  the results of its steps. A team in production would take an existing engine, so the
  template does too. The server and the Python SDK are under the MIT licence.
- `temporalio`, Temporal's Python SDK, version 1.37.0.
- Temporal's development server, `temporal server start-dev --db-filename <file>`, for
  a run on a person's machine. It is one command of the `temporal` tool, needs no
  Docker, keeps its state in the file, and has a web view of each run.
- Python 3.12.
- The OpenAI SDK for Python, version 3, for the real decision model. It is the client a
  production caller uses, and it takes another server's address in place of OpenAI's.
  The OpenAI Agents SDK is not used.
- Dataclasses and `StrEnum` from the standard library for what Temporal carries. They
  pass through the workflow's sandbox with no setup.
- `sqlite3` from the standard library for the example's payment ledger and the
  stand-in model's record of its calls. Both survive a killed process.
- `argparse` for the commands. There is no HTTP service of the project's own.
- `uv` to run the commands and the tests. It is the Python tool in
  `docs/agents/CHECKS.md`.
- pytest with `pytest-asyncio`, `ruff` and `ty` for the checks, as
  `docs/agents/CHECKS.md` gives for a Python backend. This repo has no frontend, so it
  sets up only that half. Workflow tests use Temporal's test environment that skips
  time.
- `npm run check` to run the checks, with `lefthook` for the pre-commit hook, as
  `docs/agents/CHECKS.md` names them. Node.js is needed for the checks only.
