---
title: When work in the background fails
summary: How to know that a task of the server has failed, what each one leaves undone and how to do it again.
also: [error, crash, thread, scheduled, stuck, traceback, not published, monitor, troubleshoot]
---
## In short

Look at the output of the server: each failure is written there, with its cause. Correct the cause. Almost all the tasks try again by themselves, and all of them begin again when the server starts. Nothing sends a notice.

## When to use it

When something that should happen by itself has not happened. What each task does is in [Work in the background](../mechanisms/jobs.md).

| What you see | The task |
|---|---|
| A change signed for today is not published | `scheduled` |
| A permission did not begin or did not end on its day | `access` |
| A customer's change goes on being checked for more than an hour | `checking` |
| Old values are not deleted, or nobody is told of a promise without a case | `tracing` |
| **What to fix** has a count from hours ago | `quality` and `signals` |
| There are no suggestions after publishing | `suggestions` |

## Steps

1. Check that the server is on. If it was off, what waited is done when it starts.
2. Look for `Traceback` in its output. The last line of each one says what happened, and the lines above it, in which file.
3. Correct the cause. The usual ones:

- **The database does not answer.** Start it with `docker compose up -d --wait`.
- **A signed change does not fit any more.** It has gone back to its author. It is in [Drafts](../screens/drafts.md), with the reason, and it needs another signature.
- **A mistake in the code.** Write a test that repeats it, and correct it.

4. Wait for the next turn, or start the server again.

### The long runs with the model
A test, an extraction or a full check that stops halfway keeps what it had done. Its page says so. The most usual cause is that the provider does not answer or that the key has no money left. Start it again from its page: it costs money.

## How to know that it worked

- There are no new errors in the output.
- What was missing has happened: the change is in [History](../screens/history.md), or the count has a new time.

## How to go back

There is nothing to undo. Starting the server again is safe: each task takes a lock or its row, so nothing is done twice.
