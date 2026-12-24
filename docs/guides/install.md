---
title: Install it
summary: From nothing to the web open on your computer, with the invented companies in it.
also: [node, npm, next, setup, start, run, requirements, docker, uv, first time, quick start]
code: [requirements.txt, docker-compose.yml, sign-on/realm.json, load.py]
tests: [tests/test_web.py, tests/test_poc.py]
commands: [load.py, server.py]
---
## In short

You need uv, Docker, Node and the key of a model. There are two programs: one in Python, which decides and has the data, and the web. The web is at `http://localhost:3000`, with two invented companies. Without a key the web opens too, but the assistant does not answer.

## When to use it

The first time, on each computer. If you already have it and want the last version, see [Update it](update.md).

- [uv](https://docs.astral.sh/uv/getting-started/installation/) brings Python if you do not have it. It has to be 3.12 or later.
- Docker runs the database, PostgreSQL 16, and a small sign-on, so that you can come in as somebody of the invented staff.
- [Node](https://nodejs.org/) runs the web. It has to be 22.18 or later.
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

3. Start the database and the sign-on, and load the content, the invented customers and the invented staff:

```
docker compose up -d --wait
uv run python load.py
```

4. Give the key of your model, and start the program. Leave it running:

```
export ANTHROPIC_API_KEY=...
uv run python server.py
```

5. In another terminal, start the web. `npm install` is only for the first time and after each update:

```
cd web
npm install
npm run dev
```

6. Open `http://localhost:3000` and sign in as somebody of the invented staff: their id, such as `marta`, and the password `ontall`. The ids are in `knowledge/<company>/people.yaml`. `jon` is somebody to whom nobody has given a permission.

### If you want something different
- **Another port for the web**: `npm run dev -- --port 3001`. The sign-on has to know that address: add it in `sign-on/realm.json`, and start the sign-on again with `docker compose up -d --force-recreate sign-on`.
- **Another port for the program**: write it after its name, as in `uv run python server.py 8080`, and tell the web: `API_URL=http://127.0.0.1:8080 npm run dev`.
- **A faster web**, if you are not going to change it: `npm run build` once, and then `npm start` instead of `npm run dev`.
- **Windows PowerShell**: the key is given with `$env:ANTHROPIC_API_KEY="..."`.
- **The sign-on of your company**: see [Sign in and out](../mechanisms/sign-in.md).
- **Another PostgreSQL**: put its address in `DATABASE_URL`. It has to use UTF-8.

## How to know that it worked

- The program writes the model that it uses and then `Ready at http://localhost:8000`. That address is only for the web: there is nothing to see in it.
- The [home page](../screens/home.md) shows the content that is loaded.
- In the [test bench](../screens/bench.md), a customer asks and gets an answer. That calls the model and costs money.

### If something fails
| What you see | What to do |
|---|---|
| `The database does not answer` | Start Docker, and then `docker compose up -d --wait` |
| `is not set: the page opens, but nobody will answer` | Set the key in the terminal of the program, and start it again |
| “The server does not answer” on a page | The program in Python is not running: `uv run python server.py` |
| The home page says how to begin | Nothing is loaded: `uv run python load.py` |
| Your data is gone after renaming the folder | Docker names the database after the folder. Give it its earlier name, and the data is there again |
| It does not open from another computer | It only answers on its own. To put it somewhere else, it needs the sign-on of your company and `WEB_URL` |
| “The company's sign-in does not answer” | `docker compose up -d --wait`. The sign-on takes up to a minute the first time |

## How to go back

1. Press Ctrl+C in the two terminals.
2. `docker compose down` stops the database and keeps the data.
3. `docker compose down -v` deletes the data too: conversations, drafts, experiments and what was published. It cannot be undone. [Make a copy](back-up-restore.md) first.
