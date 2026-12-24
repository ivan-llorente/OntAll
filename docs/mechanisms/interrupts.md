---
title: Pauses to confirm and to identify
summary: How the assistant stops in the middle of an action, waits for the customer and goes on.
also: [interrupt, confirmation, identity, strong verification, resume, human in the loop]
code: [assistant/guard.py, assistant/chat.py]
tests: [tests/test_confirm.py]
tables: [conversation, snapshot]
---
## In short

When an action needs a yes, a datum or a proof of identity, the assistant stops halfway and is saved. The customer may answer in a second or tomorrow. Then it goes on from the same place, and the gate looks at everything again.

## The problem it solves

If the model asked “Are you sure?”, it could also decide that the answer was a yes. Here the question and the answer are of code. The model does not take part.

## How it works

| Pause | What the customer sees | What makes it go on |
|---|---|---|
| Confirm | A card with now and after | The button |
| Prove who they are | A request of the app | The answer of the app |
| Choose a country | The list of countries | One of them |
| Say a datum | A question of the assistant | What they write |

1. The model asks for an action.
2. The gate says that something is missing.
3. The conversation is saved as it is, with the question.
4. The customer answers.
5. The gate looks again with the data of that moment, and the action runs or does not.
### If they write something else
It counts as no. The card disappears, and the assistant answers what they wrote.
### If the data changed meanwhile
The card would not be true any more. Nothing is done, and code says what has changed.

## An example

A customer asks to cancel an order and sees the card. Before they press the button, the order leaves the warehouse. The gate looks again, sees that it cannot be cancelled now, and code says so.

## What it does not do

- It does not take a “yes” that is written in the middle of another sentence as a confirmation.
- The identity check of the app is simulated in this version.

## Where you see it

- In the [chat](../screens/chat.md), it is the card of a change.
- In [Conversations](../screens/conversations.md), you see what was shown and which button was pressed.

## For whoever maintains it

- They are the interrupts of Strands Agents. `Gate.before` raises one, and `pending` of the conversation keeps it.
- `snapshot` has the state of the agent. Any server can go on with it.
- Tools run one after another, so there is never more than one question.
