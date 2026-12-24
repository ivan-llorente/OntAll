---
title: Add an action
summary: How to let the assistant do something new for a customer, from the piece to the first real one.
also: [new action, tool, effect, permission to act, level, confirmation, shows]
---
## In short

An action is a piece, not a program. You write what it does, what it needs and which rules it has to meet. The assistant gets it as a tool by itself. It is born off in every country, until somebody gives it autonomy.

## When to use it

When customers ask for something that the systems of the company can do, and now a person does it.

If it needs a system that is not connected, begin with [Connect a real system](real-system.md).

## Steps

1. Write the piece in the file of its department, or in a draft from **Policies**. These are the fields that decide:

| Field | What it decides |
|---|---|
| `target` | On what it is done, such as a card |
| `parameters` | What has to be asked, such as the new limit |
| `conditions` | What has to be true of the thing, such as that the card is active |
| `policies` | The rules that code checks first |
| `level` | How much harm it can do. It decides whether the customer confirms and proves who they are, and whether only a person does it |
| `effect` | What it does, in words |
| `shows` | What the customer sees before they confirm |
| `second_signature` | When two people of the staff are needed |

2. Write its texts in every language, in `action_texts` of `languages.yaml`: title, button, done and not done. Without one of them, the content does not load.
3. Say what it leaves changed, in `effects` of `knowledge/settings.yaml`. That is what the simulated system does.
4. Link it from the articles, the reasons or the procedures that offer it.
5. Write tests for it in `cases.yaml`: one that has to go well, one that a rule refuses, and one in each country where it changes.
6. Load it, or sign its draft.
7. Run its tests, with `uv run python evaluate.py`. There it works although it is off, because each test has data of its own. It costs money.
8. Turn it on, country by country, with a plan: [Give more autonomy to an action](../processes/more-autonomy.md).
9. Try it in the [test bench](../screens/bench.md), also with a system that refuses and with one that does not answer. There it follows its autonomy, as with customers.

The levels are in [The gate](../mechanisms/gate.md). When in doubt, choose the one that asks for more.

## How to know that it worked

- Its tests pass, those that refuse too.
- In [Autonomy](../screens/autonomy.md) it is there, off until you turn it on.
- Once it is on, the customer of the test bench gets a card to confirm. When they do, the data on the right change.

## How to go back

Turning it off in **Autonomy** is one click. If it is urgent, **Stop now** stops it in all the countries. What was done to a customer is not undone by itself: it needs another action or a person.
