---
title: Update it
summary: How to bring the last version to a copy that you already have, without losing what is in it.
also: [upgrade, git pull, new version, load.py stops, replace, export, reset data]
commands: [load.py --replace, load.py --export]
---
## In short

Stop the two programs, bring the code, load the content again and start. The database updates itself and keeps what it has. If somebody has published changes from the console, loading stops and tells you, so that you do not lose them.

## When to use it

When there is a new version of the program or of the files in `knowledge/`.

## Steps

1. [Make a copy](back-up-restore.md) of the database, if what is in it matters to you.
2. Press Ctrl+C in the two terminals.
3. Bring the new version:

```
git pull
uv pip install -r requirements.txt
uv run python load.py
uv run python server.py
```

4. And in the other terminal:

```
cd web
npm install
npm run dev
```

5. If the invented customers have changed, press **Reset data** in the [test bench](../screens/bench.md). It puts their data as they were at the beginning, and deletes all the conversations and cases of the company.

### If you had it when there were two companies
Until December 2026 there were a bank with seven departments and a shop. Now there is one bank, with Cards and Lending. `load.py` publishes the new content, but it deletes nobody: the shop, the staff and the customers of before stay in the database. To see only what there is now, begin with a new one. This deletes everything in it, so [make a copy](back-up-restore.md) first if something matters to you:

```
docker compose down -v
docker compose up -d --wait
uv run python load.py
```

### If loading stops
`load.py` lists the changes that were published from the console and that the files would undo. That company keeps what it had, and the others are loaded. You choose:

- **Keep them**: take what is published to a folder, with `uv run python load.py banco-alisio --export FOLDER`. The program says which files to put in `knowledge/banco-alisio/` and which ones they take the place of. The comments of the originals are lost. Then load again.
- **Undo them**: `uv run python load.py banco-alisio --replace`. Customers get what the files say. The earlier release is still there.

## How to know that it worked

- `load.py` ends with the list of releases. The one with `*` is the one that customers use.
- `uv run python migrate.py --list` says `done` in every line.
- The web opens.

## How to go back

- **The content**: `uv run python load.py banco-alisio --use N` publishes an earlier release. See [Publish and go back from the terminal](publish-and-go-back.md).
- **The program**: go back to the earlier version of the code. If there were new migrations, the tables do not go back by themselves: bring the copy that you made.
