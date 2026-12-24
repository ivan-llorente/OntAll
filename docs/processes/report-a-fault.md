---
title: Somebody reports a fault
summary: What happens when a customer or a human agent says that an answer is not right.
also: [not right, feedback, thumbs down, error, wrong answer, notice]
code: [assistant/front.py, desk/inbox.py, desk/cases.py]
tests: [tests/test_inbox.py, tests/test_cases.py]
---
## In short

A customer presses **Not right** under a reply, or a human agent presses **Report a fault** in a case. The notice reaches the owner of the piece and whoever reviews that country. They correct it in a draft or say why there is nothing to change. If it may do harm, whoever is on call is told too.

## When it begins

| Who | Where | What they say |
|---|---|---|
| A customer | Under a reply of the chat | It is not true, it does not answer me, or I do not understand it |
| A human agent | In a case or a complaint | Which piece, what is wrong, and if it can do harm now |
| Independent control | In a conversation or in the history | A finding |

## The way

| Step | Who | Where | Do customers notice? |
|---|---|---|---|
| 1. Report it | A customer or the staff | The chat, or the case | No |
| 2. Read it | Whoever looks after the piece | Inbox, “To look at” | No |
| 3. Decide | The same person | The same place | No |
| 4. Correct it, if it is needed | The same person, and another who signs | The draft and the review | **Yes, when it is signed** |

## Step by step

### 1. Report it
The customer does not get another answer for it. The page offers them a person and a complaint. Whoever reports from a case goes on attending it.
### 2. Read it
In the [inbox](../screens/inbox.md) you see the piece, what is wrong and the conversation from which it comes.
### 3. Decide
| What you see | What to do |
|---|---|
| It is wrong and may do harm | [Stop it](emergency-stop.md), and then correct it |
| It is wrong | **Create a draft** |
| It is about no piece | **Write a new piece** |
| It is right | **Nothing to change**, with your reason |
### 4. Correct it
As in [any change](change-an-answer.md).

## Where it can turn off

| What happens | What to do |
|---|---|
| The reply was wrong and the piece is right. | It is not of the content. Quality looks at it as a problem or as [a test](failed-test-to-fix.md). |
| Many customers report the same. | They are together in [What to fix](../screens/quality.md), with how many they are. |
| The reply used no piece. | Whoever reviews that country gets it. |
| The piece is not there any more. | Any owner can close the notice. |

## How it ends

The notice leaves the list with what was decided. A human agent reads it in [Cases](../screens/cases.md), under “What you have reported”. If somebody reports the same piece again, there is another notice.

## Time limits

| What | How long |
|---|---|
| To answer a notice | No limit |
| If it can do harm now | Whoever is on call is told at once, in the console |

## For whoever maintains it

- A report of a customer keeps the reply and the pieces that it used, so nobody has to guess them.
- The same reports are counted by `desk/signals.py` for What to fix.
- `desk/inbox.py` says who has to see each notice.
