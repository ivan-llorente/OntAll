---
title: Install it
summary: From nothing to the web open on your computer, with the invented companies in it.
also: [setup, start, run, requirements, docker, uv, first time, quick start]
code: [requirements.txt, docker-compose.yml, load.py]
tests: [tests/test_web.py, tests/test_poc.py]
commands: [load.py, server.py]
---
## In short

You need uv, Docker and the key of a model. Seven commands later, the web is at `http://localhost:8000`, with two invented companies. Without a key the web opens too, but the assistant does not answer.

## When to use it

The first time, on each computer. If you already have it and want the last version, see [Update it](update.md).

- [uv](https://docs.astral.sh/uv/getting-started/installation/) brings Python if you do not have it. It has to be 3.12 or later.
- Docker runs the database, PostgreSQL 16.
- For the model, see [Use a real model](real-model.md).

## Steps

1. Bring the code:

```
git clone https://github.com/ivan-llorente/OntAll.git
cd OntAll
```

2. Prepare Python. There is no need to activate anything: `uv run` does it.

```
uv venv --python 3.13
uv pip install -r requirements.txt
```

3. Start the database and load the content, the invented customers and the invented staff:

```
docker compose up -d --wait
uv run python load.py
```

4. Give the key of your model, and start the web:

```
export ANTHROPIC_API_KEY=...
uv run python server.py
```

5. Open `http://localhost:8000`.

### If you want something different
- **Another port**: write it after the program, as in `uv run python server.py 8080`.
- **Windows PowerShell**: the key is given with `$env:ANTHROPIC_API_KEY="..."`.
- **Another PostgreSQL**: put its address in `DATABASE_URL`. It has to use UTF-8.

## How to know that it worked

- The program writes the model that it uses and then `Open http://localhost:8000`.
- The [home page](../screens/home.md) shows the content that is loaded.
- In the [test bench](../screens/bench.md), a customer asks and gets an answer. That calls the model and costs money.

### If something fails
| What you see | What to do |
|---|---|
| `The database does not answer` | Start Docker, and then `docker compose up -d --wait` |
| `is not set: the page opens, but nobody will answer` | Set the key in the same terminal, and start the web again |
| The home page says how to begin | Nothing is loaded: `uv run python load.py` |
| Your data is gone after renaming the folder | Docker names the database after the folder. Give it its earlier name, and the data is there again |
| It does not open from another computer | It only answers on its own. It has no real sign-in, so do not open it to others |

## How to go back

1. Press Ctrl+C where the web runs.
2. `docker compose down` stops the database and keeps the data.
3. `docker compose down -v` deletes the data too: conversations, drafts, experiments and what was published. It cannot be undone. [Make a copy](back-up-restore.md) first.
