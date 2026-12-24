---
title: Migrate the database
summary: How the tables are brought up to date, and what to do if a migration fails.
also: [schema, tables, yoyo, flyway, pending, upgrade]
commands: [migrate.py, migrate.py --list]
---
## In short

You almost never have to do anything: the web, the loading and the experiments update the tables when they start. There is a command to see what is missing, and to do it without starting anything else.

## When to use it

- To see whether a database is up to date.
- To update it before the web starts, for example after making a copy.
- When a migration has failed.

To write a new one, see [Add a migration](migration.md).

## Steps

1. See what there is. Each line says `done` or `pending`:

```
uv run python migrate.py --list
```

2. Run what is missing:

```
uv run python migrate.py
```

### If one fails
1. Read the error. That migration has changed nothing, because each one runs whole or not at all. The earlier ones stay.
2. Correct the cause: a full disk, a table changed by hand, or a mistake in the file.
3. If the file is new and has not run anywhere, correct it. If it has already run somewhere, write another one.
4. Run it again.

## How to know that it worked

Every line of `migrate.py --list` begins with `done`.

## How to go back

Migrations only go forward. To go back, [bring the copy](back-up-restore.md) that you made before, with the code of that moment.
