---
title: Running an action and checking it
summary: How a change is done only once, and how it is known that it was really done.
also: [idempotency, transaction, verify, retry, side effects, unknown, reconcile]
code: [assistant/systems.py, assistant/checking.py]
tests: [tests/test_confirm.py]
jobs: [checking]
---
## In short

Asking a system for a change is not enough to know that it was done. Code asks for it once, reads the data again and says what it sees. If there is no answer, it does not ask again: it goes on reading until it knows, or a person takes it.

## The problem it solves

Systems fail in the worst moment: the change was done and the answer was lost. If the chat tried again, it could pay twice. If it said “it failed”, it would be lying.

## How it works

1. The data of the customer are locked, so that nobody changes them meanwhile.
2. The gate looks one last time.
3. The change is asked for, with a key of its own.
4. The data are read again.

| What is read | What is said | What happens next |
|---|---|---|
| The change is there | Done | Nothing |
| It is not there | Not done | The customer may try again |
| Nothing can be read | Not known yet | Code goes on looking |
### While it is not known
It looks again after 5 seconds, 30 seconds and 2 minutes, and then every 10 minutes for up to an hour. The customer sees how it ends without writing. If it is still not known, a person of the team gets a case.
### Twice the same
The key belongs to the request. A second press, a reload or two servers at once find the key, and the change is not done again.

## An example

A customer blocks a card and the system does not answer. The chat says “not known yet”. After 30 seconds it reads the card, sees that it is blocked and says it. It never asked for it twice.

## What it does not do

- It does not undo a change that was done. That is another action.
- It does not know what happens inside the system of the company. It only believes what it reads.

## Where you see it

- In the [chat](../screens/chat.md), as the card of the result.
- In [What to fix](../screens/quality.md), if they fail often.
- In [Autonomy](../screens/autonomy.md), as changes that were not applied.

## For whoever maintains it

- `CHECKS` in `assistant/systems.py` has the times. The next one is in `action_done`, so a restart loses nothing.
- The thread `checking` looks every second at what is due, for all the conversations.
- The systems are simulated in the tables `thing`, `action_done` and `system_change`. `Systems` is the class to write again for a real one.
