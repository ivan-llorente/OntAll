# For whoever changes this repository

OntAll is a portal with two products on a company's ontology and rules. OntAll Assistant answers customers with signed content; customer support is its first use. OntAll Flows (`flows/`, a simulation) carries processes of operations to their end. A backend service can bring cards from its own artifacts (`backends/`, also a simulation), and each product only sees those that are for it. In both products, code decides what may be done. Python 3.13 with the HTTP server of its library, PostgreSQL 16, Strands Agents, and a web in Next.js and React, in `web/`, that asks everything of the Python program. How it all works is in `docs/`, or at `/how-it-works` in the web.

## Commands

- Install: `uv venv && uv pip install -r requirements.txt`, and `docker compose up -d` for the database.
- Load the invented bank: `uv run python load.py`. It is the only company in `knowledge/`, with a team of Cards and another of Lending. The other two, in `tests/knowledge/`, are only for the tests: a shop, which proves that nothing here is about banks, and a bigger bank.
- Web: `uv run python server.py` for the program, and in another terminal `cd web && npm install && npm run dev`, at http://localhost:3000. It needs Node 22.18 or later.
- Tests: `uv run python -m pytest -q`. They need PostgreSQL, and no key: no test calls a model. They make a database of their own and delete it, so nothing has to be loaded.
- Tests of the web, in `web/`: `npm run types`, `npm test`, and `npm run build && npm run e2e`, which opens every page in a browser. The first time: `npx playwright install chromium`.
- Documentation: `uv run python docs.py`, `uv run python docs.py --write` for the lists that are made from the code, and `uv run python docs.py --affected main` for what a change touches.
- Pictures of `README.md`, when a screen in them looks different: `uv run --with playwright python pictures.py`.
- After changing `web/style.css`, the pieces of `knowledge/` or a rule: `uv run python explain.py`.

## What must always be so

- Nothing runs without the gate (`knowledge/check.py`, `assistant/guard.py`). The model never decides whether an action may be done.
- Nobody signs what they have written, and the AI signs nothing.
- Customers only get what is published. A conversation keeps the release with which it began.
- The Python program checks each permission. The web only shows, and never reads the database.
- `check.py` never reads the database.
- The tables change with a new file in `migrations/`. The one before is never edited. Pieces never go in a migration: `load.py` brings them.
- The code asks for a rule of the company with `setting()`, and never has its value written.
- The repository is public: no keys, no names of real people, no links to private pages, no paths of a computer.

## When a change is finished

1. Its tests pass, and it has tests of its own.
2. **Its documentation is in the same pull request**: the page of the screen, the process or the mechanism that changes says what is so now. It has to be complete, and easy for those who maintain the product and for those who use it. How to write it: `docs/guides/document-a-change.md`.
3. `uv run python docs.py` finds nothing. Nothing new goes in `docs/pending.yaml`, which only gets shorter.
4. If a screen looks different, somebody has looked at it: wide, narrow, light and dark.
