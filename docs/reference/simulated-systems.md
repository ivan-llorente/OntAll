---
title: Simulated systems
summary: What stands in for the real systems of a company, how to make them fail, and what is invented.
also: [mock, fake, stub, test data, simulation, invented customers, reset data, silent]
---
## How to read it

Nothing here is connected to a real company. This page says what is simulated, and what each thing does. To put a real one in its place, see [Connect a real system](../guides/real-system.md).

## What is simulated

| What | How it is now |
|---|---|
| The system that keeps the customers' things | The table `thing`, in the same database |
| The changes that an action makes | What `effects` says in `knowledge/settings.yaml` |
| The customers and their data | They are invented, in `state.yaml` of each company |
| The sign-in of customers and staff | You choose somebody in a list |
| The identity check in the app | Three buttons: it passes, it fails, or the service does not answer |
| What is finished in the app | It is noted in `to_sign`, and nothing else happens |
| The human agents | They are invented, with their team, country and limit |

What is not simulated: the rules, the gate, the confirmation, the reading after each action and the permissions.

## How the system can behave

You choose it in the [test bench](../screens/bench.md), under the card to confirm. In any other place it always answers.

| Name in the code | What it does | What the customer reads |
|---|---|---|
| `answers` | Makes the change and says so | That it is done |
| `refuses` | Does nothing and says no | That it has not been done |
| `silent_done` | Makes the change and does not answer | That it is not known yet. When it is read again, that it is done |
| `silent_not_done` | Does nothing and does not answer | That it is not known yet. Later, that it has not been done |

## The two calls

`assistant/systems.py` only talks to the system with these:

| Call | What it is given | What it gives |
|---|---|---|
| `ask` | A key, the customer, the thing, the changes and what had been read | `done`, `refused`, or `changed` if the thing is not as it was read. Or no answer |
| `read` | The key, the customer and the thing | How the thing is, and whether that key was carried out |

The same key makes the change only once.

## The tables

| Table | What it has |
|---|---|
| `thing` | Each thing of each customer: accounts, cards, loans, orders. The database only shows those of the customer of the conversation |
| `system_change` | The keys that the system has carried out |
| `action_done` | Each action that was asked for, and how it ended |
| `to_sign` | What the customer has to finish in the app |

## Begin again

**Reset data**, in the test bench, puts the invented customers as they were at the beginning. It also deletes the conversations, the cases and the reports of that company, and it cannot be undone. The content, the experiments and the staff stay.
