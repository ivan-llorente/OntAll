---
title: The database, and keeping customers apart
summary: What PostgreSQL keeps, and how it makes sure that nobody reads the data of another customer.
also: [postgresql, storage, row level security, transactions, schema, isolation]
code: [assistant/db.py, migrate.py, measure.py]
tests: [tests/test_poc.py]
commands: [measure.py, measure.py --conversations]
tables: [thing]
variables: [DATABASE_URL]
---
## In short

Everything is in one PostgreSQL: the content, the conversations, the cases, the tests and who may do what. The server keeps nothing in its memory. For the data of customers, the database itself hides those of the others, so a mistake in the program does not show them.

## The problem it solves

If keeping customers apart depended only on each query being well written, one forgotten condition would be enough to show the account of somebody else.

## How it works

| Protection | What it does |
|---|---|
| Rows of each customer | While a customer is attended, the database only shows and changes their rows |
| Rows of each reader | The internal content is not in what the customer's assistant can read |
| Transactions | A change is done whole, or not at all |
| Locks | Two changes of the same thing take turns |
| Migrations | The tables change with numbered files, and always in the same order |
### What there is inside
| Group | For example |
|---|---|
| Content | Releases, pieces, versions, drafts and sources |
| Conversations | Messages, what happened inside, and the values that are deleted |
| Attention | Cases, complaints and signatures |
| Quality | Tests, experiments, failures and what to fix |
| The company | People, permissions, settings and the record |
| Simulated systems | The data of the invented customers, and their changes |

## An example

By mistake, a new query forgets to ask for the customer. In the conversation of one of them, the database gives only their rows. The mistake is seen in the tests, and nobody has seen the data of anybody else.

## What it does not do

- It does not encrypt the data. That is done by whoever installs the database.
- It does not make copies by itself. See the guide to back up.
- It does not protect from somebody who has the password of the database.

## Where you see it

- You do not see it in the web. In the reference there is the list of tables.

## For whoever maintains it

- `DATABASE_URL` says where it is. Without it, the one of `docker-compose.yml` is used.
- `as_customer` in `assistant/db.py` puts the role `assistant_customer`, which only reaches the rows of that customer. It is a row level security policy on `thing`.
- `thing` has the simulated data of the customers. In a real company, those data are in its systems.
- Up to 10 connections are open at once. The database has to be UTF-8.
- The tables only change with a new file in `migrations/`. See [Add a migration](../guides/migration.md).
- `uv run python measure.py 10000 100000` fills the database with that many invented articles, says how long each question takes, and deletes them. It calls no model.
- `uv run python measure.py --conversations 2000` makes invented conversations, to see [What to fix](../screens/quality.md) with something in it. With 0 it deletes them.
