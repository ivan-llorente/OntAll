---
title: Publish and go back from the terminal
summary: How to load files as a release, test it before customers get it, publish it and go back.
also: [release, rollback, deploy, load.py, draft release, reserved questions, seed, ingest]
code: [load.py, ingest.py]
tests: [tests/test_releases.py]
commands: [load.py --draft, load.py --use, load.py --delete, load.py --list, load.py --note, load.py --sources, load.py --reserved, ingest.py, ingest.py --topic, ingest.py --source, ingest.py --as, ingest.py --check, ingest.py --again]
---
## In short

`load.py` turns the files of `knowledge/` into a release. It can be published at once or kept to be tested. Going back is publishing an earlier one. Nobody signs what is loaded this way, so in daily work use the console.

## When to use it

- To begin with a company, or when you change its files.
- To go back with everything at once, if a release is wrong.
- To see which releases there are.

To change one answer, see [Change what customers read](../processes/change-an-answer.md). To stop one at once, see [Stop something at once](../processes/emergency-stop.md).

## Steps

### Publish in two steps
1. Make the release without publishing it. Customers keep the one that they have:

```
uv run python load.py banco-alisio --draft --note "New fees"
```

2. Test it with the number that it gives you. It costs money:

```
uv run python evaluate.py --release 7
```

3. Publish it:

```
uv run python load.py banco-alisio --use 7
```

Without `--draft`, `load.py` publishes at once.
### Go back
1. See the releases with `uv run python load.py --list`. The one that customers use has `*`. Those with `test` never reached them.
2. Publish the good one with `--use` and its number.

Open conversations go on with the release with which they began.
### Delete one
`uv run python load.py banco-alisio --delete 7` deletes a release that nobody uses. It cannot be undone.
### Load other things
- **Invented documents**, in [Sources](../screens/sources.md): `uv run python load.py banco-alisio --sources`. Each one waits for its weight.
- **What the company asks of the work**, in [Demands](../screens/demands.md): `uv run python load.py` brings `demands.yaml` each time. It is not part of a release, so going back does not change it.
- **Reserved questions**, which whoever writes does not see: `uv run python load.py banco-alisio --reserved FILE`. Keep the file outside this folder, because the repository is public.
### Turn documents into drafts
`uv run python ingest.py banco-alisio` does the same as the button of the console. It calls the model and costs money. Nothing is published.

- `--topic` or `--source` do only one topic or one document.
- `--as` does it as somebody of the staff, only with what they may read and change.
- `--check` does it apart with the invented documents, and says what came out wrong. If you stop it, it goes on where it was. `--again` begins from nothing.

## How to know that it worked

- `load.py --list` has `*` beside your release.
- It is in [History](../screens/history.md), as loaded or restored from the terminal.

## How to go back

Publish the release that there was before, with `--use`. The figures of what happened meanwhile are not lost: each conversation says which release it used.
