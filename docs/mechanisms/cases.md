---
title: Cases
summary: What a case has inside, who sees it and how it goes back to the chat.
also: [ticket, handover, human agent, queue, assignment, deadline]
code: [desk/cases.py, assistant/attending.py, assistant/deadlines.py, assistant/hours.py]
tests: [tests/test_cases.py, tests/test_hours.py]
tables: [support_case, case_message, case_action, case_help, case_moved]
---
## In short

A case is a conversation that waits for a person. It has the summary, the conversation, the data and what may be done, each thing with its origin. The team and the country decide who sees it. While it is open, the person answers in the same chat, and the same gate checks what they do.

## The problem it solves

In many chats, passing to a person is beginning again: the customer explains everything twice. And if the summary mixes what is checked with what the customer said, the person believes something false.

## How it works

| Part of a case | Who says it |
|---|---|
| What is checked | Code, from the systems |
| What they say | The customer |
| The summary | The AI, and it says so |
| What was agreed | The person who closes it |

A case goes through these states: open, waiting for the customer, solved, or passed to another team.
### Who sees it
Human agents with that department and that country. The others only know that it exists.
### By when
Each company says how long there is, by kind of case. It is counted in the hours of the team, with its public holidays. If something is not known, no time is promised.
### While somebody has it
The assistant does not answer. The person writes, and may ask the AI for a draft. What they prepare is confirmed by the customer in the chat.
### When it is closed
The assistant attends the customer again. It remembers what was agreed for 30<!-- = assistant.attending.REMEMBERED --> days.

## An example

A case comes in on Friday at 19:00, with one working day to answer. The team opens from Monday to Friday, until 18:00. The time begins to count when it opens on Monday. The card of the customer says when there will be people.

## What it does not do

- It does not share out the cases by itself. Somebody takes them, or the supervisor gives them.
- It does not send an email or a message. The answer is in the chat.

## Where you see it

- In [Cases](../screens/cases.md) and in [Shift](../screens/shift.md).
- In [A request reaches a person](../processes/to-a-person.md), step by step.

## For whoever maintains it

- `support_case` is the case. `case_message` has what the person writes, and `case_action` what they prepare.
- `assistant/deadlines.py` says by when, with `deadlines` of `settings.yaml`. `assistant/hours.py` counts the hours that are open.
- `apart` in `desk/cases.py` says who has taken part, for complaints and for second signatures.
