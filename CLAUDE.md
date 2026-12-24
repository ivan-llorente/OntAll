# For whoever changes this repository

OntAll makes assistants built on a company's ontology and knowledge graph: they answer with signed content, and code decides what may be done. Customer support is the first use, and the only one built. Python 3.13 with the HTTP server of its library, PostgreSQL 16, Strands Agents, and a web of plain JavaScript modules without a build. How it all works is in `docs/`, or at `/how-it-works` in the web.

## Commands

- Install: `uv venv && uv pip install -r requirements.txt`, and `docker compose up -d` for the database.
- Load the invented companies: `uv run python load.py`. Before the tests too, on a new database.
- Web: `uv run python server.py`, at http://localhost:8000
- Tests: `uv run python -m pytest -q`. They need the database, and no key: no test calls a model.
- Documentation: `uv run python docs.py`, `uv run python docs.py --write` for the lists that are made from the code, and `uv run python docs.py --affected main` for what a change touches.
- Pictures of `README.md`, when a screen in them looks different: `uv run --with playwright python pictures.py`.
- After changing `web/style.css`, the pieces of `knowledge/` or a rule: `uv run python explain.py`.

## What must always be so

- Nothing runs without the gate (`knowledge/check.py`, `assistant/guard.py`). The model never decides whether an action may be done.
- Nobody signs what they have written, and the AI signs nothing.
- Customers only get what is published. A conversation keeps the release with which it began.
- The server checks each permission. The page only shows.
- `check.py` never reads the database.
- The tables change with a new file in `migrations/`. The one before is never edited. Pieces never go in a migration: `load.py` brings them.
- The code asks for a rule of the company with `setting()`, and never has its value written.
- The repository is public: no keys, no names of real people, no links to private pages, no paths of a computer.

## When a change is finished

1. Its tests pass, and it has tests of its own.
2. **Its documentation is in the same pull request**: the page of the screen, the process or the mechanism that changes says what is so now. It has to be complete, and easy for those who maintain the product and for those who use it. How to write it: `docs/guides/document-a-change.md`.
3. `uv run python docs.py` finds nothing. Nothing new goes in `docs/pending.yaml`, which only gets shorter.
4. If a screen looks different, somebody has looked at it: wide, narrow, light and dark.
