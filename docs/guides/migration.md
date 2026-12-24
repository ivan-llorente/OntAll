---
title: Add a migration
summary: How to change the tables of the database without losing what is in them.
also: [schema change, alter table, new table, column, yoyo, sql, flyway]
---
## In short

Write a new file with a number, in plain SQL. Never touch one that there was. It runs by itself the next time that something starts, whole or not at all.

## When to use it

When you need a table, a column, an index or a rule in the database. The content never goes in a migration: that is loaded with `load.py`.

## Steps

1. See which is the last one, in `migrations/`.
2. Write the next one, with its number and what it does in its name, such as `0044.what-it-does.sql`. Its first line says which one goes before:

```
-- depends: 0043.copies-that-come-back

-- What a table or a column is for. One comment for each.
alter table draft add column example text;
```

3. Write a comment above each new table. [Tables](../reference/tables.md) shows it.
4. Think of the data that are already there. A column that cannot be empty needs a value for the old rows.
5. If the table has data of customers, limit who reads it, as the first migration does with `thing`.
6. If two people have written the same number, the second one changes theirs before it reaches `main`.
7. Try it on a copy with data, and not only on an empty database: [Back up and restore](back-up-restore.md).
8. Say in the documentation what the new table has, in `tables` of the header of a page.

## How to know that it worked

- `uv run python migrate.py` runs it, and `migrate.py --list` says `done`.
- All the tests pass on a new database, and on one that had data.

## How to go back

Until it has run in the database of somebody else, correct the file and make your database again. Afterwards, write another migration that undoes it.
