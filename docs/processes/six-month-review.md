---
title: Review permissions every six months
summary: How whoever is responsible says again whether each person still needs what they may do.
also: [recertification, access review, audit, keep, remove, periodic]
code: [desk/access.py]
tests: [tests/test_access.py]
---
## In short

Every six months the program asks again about every permission. Whoever is responsible for each person says **Keep**, **Reduce** or **Remove**. They have 10 working days. What nobody answers is suspended on the last day, so that no permission stays only because nobody looked.

## When it begins

By itself, 6<!-- = desk.access.MONTHS --> months after the last one. The access administrator can also press **Begin a review**.

## The way

| Step | Who | Where | Do customers notice? |
|---|---|---|---|
| 1. It begins | The program, or the access administrator | Access | No |
| 2. Decide on each permission | Whoever is responsible for that person | Access, or their inbox | No |
| 3. Suspend what has no answer | The program | Inside | No |

## Step by step

### 1. It begins
Everybody who is responsible for somebody gets a notice in their [inbox](../screens/inbox.md).
### 2. Decide on each permission
For each one you see what it lets them do and how many times they used it in 6 months. Nothing is marked beforehand, because it is easy to say yes to a full list.

If they have not signed in months, ask them before you remove it. Some permissions are for things that rarely happen, such as stopping something.
### 3. What has no answer
It is suspended on the last day. It is not deleted: it can be asked for again.

## Where it can turn off

| What happens | What to do |
|---|---|
| Whoever decides does not use the console. | The administrator notes the day and how they answered. |
| Whoever decides cannot use the console any more. | The question passes to whoever is responsible for them. |
| It would leave a change without anybody to sign. | The page says it. Name somebody first. |
| The last person who gives access has no answer. | That one is not suspended, because nobody could put it right. |

## How it ends

Each permission has a decision with its date and its person. Independent control can read it in the record.

## Time limits

| What | How long |
|---|---|
| To answer | 10<!-- = desk.access.DAYS --> working days |
| Those who have not answered are told again | After 7<!-- = desk.access.WARNS --> working days |
| The next review | 6<!-- = desk.access.MONTHS --> months later |

## For whoever maintains it

- A task of `desk/access.py` looks at the clock every 300<!-- = desk.access.EVERY --> seconds. It begins the reviews and ends them.
- The use of a permission counts signatures. It does not count stops, settings, plans or cases, and the page says so.
