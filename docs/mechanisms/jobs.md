---
title: Work in the background
summary: What the server does by itself while it is on, and what happens if it is off.
also: [cron, scheduler, threads, periodic, tasks, worker]
code: [server.py, desk/scheduled.py, desk/runs.py]
tests: [tests/test_web.py]
jobs: [scheduled, access, tracing, signals, checking, suggestions, quality]
---
## In short

The server has some tasks of its own: publishing what is for today, checking changes that nobody confirmed, counting problems or deleting old data. They are inside the same program, without anything else to install. What there is to do is in the database, so if the server is off, it is done when it starts.

## The problem it solves

Some things happen because time passes and not because somebody presses a button. If they needed another program, it would be easy to forget it, and nobody would notice until it was late.

## How it works

| Task | What it does | How often |
|---|---|---|
| `checking` | Reads again the changes that are not known | Every second, only what is due |
| `tracing` | Looks for promises without a case, and deletes old values | Every 60<!-- = assistant.tracing.EVERY --> seconds |
| `scheduled` | Publishes what is signed for today, and looks at the review dates | Every 300<!-- = desk.scheduled.EVERY --> seconds |
| `access` | Ends permissions, and begins and ends the reviews | Every 300<!-- = desk.access.EVERY --> seconds |
| `quality` | Decides which companies have something to count | Every 3,600<!-- = desk.signals.EVERY --> seconds |
| `suggestions` | Works out the suggestions of a release | After it is published |
| `signals` | Counts what to fix in one company | When `quality` starts it, or somebody presses the button |

The first time is as soon as the server starts.
### The long runs with the model
A test, an extraction or a full check are only done one at a time. They share the key of the model, and its limits. If one is going on, the page says so. The [invented customers](invented-customers.md) have a line of their own, one draft at a time.

## An example

The server is off on the night of 31 December, and a change is signed for 1 January. Somebody turns it on at 9:00. The first thing that it does is to publish it.

## What it does not do

- If the server is off, nothing is done. A change signed for a day is not published until it is on.
- They tell nobody by email if something fails. It is in the output of the server.

## Where you see it

- You do not see them. You see what they do: a published change, a notice or a count with its time.

## For whoever maintains it

- They begin in `main` of `server.py`. Each one has a function `begin` that starts a thread.
- With two servers at once, the work is not done twice: each task takes a lock in the database, or its row.
- To add one, give a name to its thread. The tests fail until the documentation says what it does.
- `desk/runs.py` has the long runs. One that is stopped keeps what it has done.
