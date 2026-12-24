---
title: Back up and restore
summary: How to copy the whole database to a file, and how to bring it back.
also: [backup, copy, dump, pg_dump, restore, disaster, move to another computer]
tests: [tests/test_poc.py]
---
## In short

All that matters is in the database: content, conversations, drafts, permissions and experiments. One command copies it to a file, and three bring it back. Nothing makes copies by itself.

## When to use it

- Before you update, or before you delete anything.
- To take it to another computer.
- Every so often, if somebody works with it.

A copy has the conversations with their data, and it is not encrypted. Keep it as carefully as the database, and never in the repository, which is public.

## Steps

### Copy
```
docker compose exec -T db pg_dump -U assistant assistant > copy.sql
```

You can do it while the web runs.
### Bring it back
This deletes what the database has now, and it cannot be undone. Copy that first, with another name.

1. Stop the web with Ctrl+C.
2. Make an empty database:

```
docker compose exec db dropdb -U assistant assistant
docker compose exec db createdb -U assistant assistant
```

3. If it is another computer, or if you had deleted the volume, make the role with which customers' data is read. If it says that it already exists, go on:

```
docker compose exec db psql -U assistant -c "create role assistant_customer nologin"
```

4. Bring the copy:

```
docker compose exec -T db psql -U assistant -q -v ON_ERROR_STOP=1 assistant < copy.sql
```

5. Start the web.

### If it stops at card_texts does not exist
The copy is from before the migration `0043.copies-that-come-back`. Its function that searches the content names another one without saying where it is. Make the empty database again, and bring the copy with this change:

```
sed "s/set_config('search_path', '', false)/set_config('search_path', 'public', false)/" copy.sql | docker compose exec -T db psql -U assistant -q -v ON_ERROR_STOP=1 assistant
```

## How to know that it worked

- The last command writes no `ERROR`.
- `uv run python load.py --list` shows the releases that there were.
- `uv run python migrate.py --list` says `done` in every line. If the code is newer than the copy, run `migrate.py`.

## How to go back

Bring the other copy, the one that you made before you began.
