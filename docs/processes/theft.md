---
title: A theft reported by somebody not signed in
summary: How somebody warns of a theft when they cannot sign in, and what the chat does and does not do.
also: [fraud, stolen, urgent, visitor, emergency, scam]
code: [assistant/chat.py, assistant/front.py, "web/app/(customer)/chat/[[...customer]]/talk.ts"]
tests: [tests/test_visitors.py]
---
## In short

Whoever has just been robbed may not be able to sign in. The chat lets them warn in three steps, without the model. It says at once what to do, and the urgent team gets a case. The chat blocks nothing, because it does not know who is writing.

## When it begins

A visitor presses **Theft or fraud** in the [chat](../screens/chat.md). The button is there if the company has an urgent team. A customer who has signed in has it too: **Yes, now** sends their case at once.

## The way

| Step | Who | Where | Do customers notice? |
|---|---|---|---|
| 1. Say if it is happening now | The visitor | The chat | Yes |
| 2. Say what happened | The visitor | The chat | Yes, they read what to do |
| 3. Leave a name and a telephone | The visitor | The chat | Yes |
| 4. Call them | The urgent team | Cases | **Yes** |

## Step by step

### 1. Say if it is happening now
If it is, the first thing that they read is what to do this minute. Nothing else is asked before.
### 2. Say what happened
A stolen card is not the same as a call from a false employee. Each one has its own advice, written and signed by the company.
### 3. Leave a name and a telephone
They are only for this case. The page never asks for numbers of cards or for codes.
### 4. The team calls them
The case is in [Cases](../screens/cases.md), among the most urgent. The human agent checks who it is before they block anything.

## Where it can turn off

| What happens | What to do |
|---|---|
| More than 5<!-- = assistant.systems.WARNINGS --> warnings come from the same browser in an hour. | That one is not sent. The page gives a telephone to call. |
| They write it instead of pressing the button. | The program looks for signs of urgency in every message, and does the same as with a customer. |
| They want the card blocked now. | They have to sign in or call. The page says how. |

## How it ends

The team has a case with a name and a telephone, and the person knows what to do meanwhile.

## Time limits

| What | How long |
|---|---|
| For the team to attend it | That of the urgent cases. In the invented bank, 15 minutes |

## For whoever maintains it

- `urgent` in `assistant/chat.py` creates the case without calling the model, so it also works when the model does not.
- `chat.urgent` in `settings.yaml` says which team gets it. Without it, the button is not shown.
- The browser sends a random name to count its warnings. It says nothing of who it is.
