---
title: A customer changes something
summary: From a request to act until it is known that it was really done.
also: [action, confirm, identity, transaction, do something, verify, unknown result]
code: [assistant/guard.py, assistant/changes.py, assistant/checking.py, assistant/systems.py]
tests: [tests/test_confirm.py]
tables: [action_done, system_change, to_sign]
---
## In short

The model understands what the customer wants, and the gate says if it may be done. The customer proves who they are if it is needed, and confirms on a card. Then code asks the system of the company for the change, and reads the data again to know if it was done.

## When it begins

A customer asks for something to be done: change a telephone, block a card, cancel an order. A question about how it is done is [another process](a-question.md).

## The way

| Step | Who | Where | Do customers notice? |
|---|---|---|---|
| 1. Ask for it | The customer | The chat | Yes |
| 2. Check the rules | The gate | Inside | Only the answer |
| 3. Prove who they are, if it is needed | The customer | The app of the company | Yes |
| 4. Confirm | The customer | The card in the chat | Yes |
| 5. Do it and check it | The program | The system of the company | Yes, how it ended |

## Step by step

### 1. Ask for it
If a datum is missing, the chat asks for it. If there are several cards or orders, it asks which one.
### 2. Check the rules
[The gate](../mechanisms/gate.md) reads the real data of the customer. If a rule says no, the customer reads why and what else there is. The model cannot change that answer.
### 3. Prove who they are
Only for sensitive actions. In this version the app is simulated, with buttons that say so.
### 4. Confirm
A card says how it is now, how it will be and what to know. Code writes it, with the data of that moment. Nothing changes until the customer presses the button.

If they write something else instead, it counts as not confirmed.
### 5. Do it and check it
The gate looks once more just before, because something may have changed while the customer was thinking. Then the change is asked for, and the data are read again.

| What is read | What the customer sees |
|---|---|
| The change is there | Done, with the time |
| It is not there | Not done, and nothing has changed |
| The system does not answer | Not known yet. **It is not asked for again** |

## Where it can turn off

| What happens | What to do |
|---|---|
| The action is not on in that country, or a person does it. | The case [goes to a person](to-a-person.md) with the data already collected. |
| The customer has to sign it in the app. | The chat prepares it, and they finish it there. |
| It is not known how it ended. | The program looks again by itself. If it still does not know, a person takes it. |
| The customer does not agree with the refusal. | They can **Talk to a manager** or [make a complaint](complaint.md). |
| Somebody stopped the action. | It does not run, although the card was already in view. |

## How it ends

The change is done and checked, or the customer knows that it was not. The conversation keeps which rules were looked at and with which values.

## Time limits

| What | How long |
|---|---|
| When a result is not known, it is looked at again | After 5 seconds, 30 seconds and 2 minutes. Then every 10 minutes, for up to an hour |
| After that hour | A person of the team gets a case |

## For whoever maintains it

- `assistant/guard.py` stops every tool of the model. Without its permit nothing runs.
- `CHECKS` in `assistant/systems.py` has the times of above. `assistant/checking.py` looks at what is due, and goes on after a restart.
- Each change has a key, so a repeated message or a second press does not do it twice.
- The systems of the company are simulated. To connect a real one, `Systems` is what has to be written.
