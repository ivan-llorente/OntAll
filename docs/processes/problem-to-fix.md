---
title: From a problem in the conversations to its fix
summary: How to find what goes wrong most often, correct it and know whether it was solved.
also: [quality, what to fix, improve, signals, unanswered questions, priorities]
code: [desk/signals.py, desk/quality.py, "web/app/(staff)/quality/page.tsx", "web/app/(staff)/quality/[signal]/page.tsx"]
tests: [tests/test_quality.py]
tables: [snapshot]
---
## In short

Every hour, code puts together the conversations of the last days where the same thing went wrong. You read some examples and decide: correct a piece, write a new one, give it to somebody, or say that it is not a problem. After the change, only the new conversations are counted.

## When it begins

By itself. [What to fix](../screens/quality.md) puts first what affects more customers.

## The way

| Step | Who | Where | Do customers notice? |
|---|---|---|---|
| 1. Choose a group and read examples | Quality, or the owner | What to fix | No |
| 2. Decide what to do | The same person | The page of the group | No |
| 3. Correct it | Whoever may change the piece | The draft | No |
| 4. Sign | Another person | The review | **Yes, when it is signed** |
| 5. See if it goes on | Quality | What to fix | No |

## Step by step

### 1. Read examples
A group says what is seen, never why. Read several conversations. If some are about something else, take them to a group of their own.
### 2. Decide what to do
| What you see | What to do |
|---|---|
| There is no answer in the content | **Propose an article** |
| The answer is wrong or is not clear | **Create a draft** |
| The answer exists and another topic opens | [Correct how it is found](wrong-topic.md) |
| A rule refuses what it should not | [Change the rule](change-a-rule.md) |
| Somebody else has to look at it | **Assign** |
| Somebody is already correcting it | **It is being fixed there** |
| It is right as it is | **It is not a problem**, with your reason |
### 3 and 4. Correct it and sign
As in [any change](change-an-answer.md). The draft remembers from which group it comes, and the group waits in “Being fixed”.
### 5. See if it goes on
When it is published, the group says “After the change of …” and counts only what comes later. If it goes on, it is there again to look at.

## Where it can turn off

| What happens | What to do |
|---|---|
| It says “Too soon to know”. | Wait. A change needs some days of conversations. |
| Something that was not a problem comes back. | It has grown by half or more. Read it again. |
| Nobody knows the right answer. | The gap in the draft says it. Assign it to whoever has the source. |
| The model failed, not the content. | Look at its [failed tests](failed-test-to-fix.md), and tell whoever maintains the assistant. |

## How it ends

The group disappears when it is not seen any more, or it stays in “Not a problem” with your reason. **Versions** of the piece says what changed in the days before and after.

## Time limits

| What | How long |
|---|---|
| It is counted again | Every hour, or with **Look again now** |
| What is counted | The last 7 days |
| Before and after a change | 14<!-- = desk.signals.AROUND --> days each |

## For whoever maintains it

- `desk/signals.py` counts customers, not messages, and leaves out the conversations of tests.
- `LEAST` says how many customers a group needs to appear. An answer that was missing appears with one.
- `GROWS`, 1.5<!-- = desk.signals.GROWS -->, says when something set aside comes back.
- No text of a customer is copied. It is read from the conversation, with its data hidden.
