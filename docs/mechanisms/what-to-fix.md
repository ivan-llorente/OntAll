---
title: What to fix
summary: How the problems of real conversations are found and put together.
also: [signals, analytics, clustering, feedback, resolution rate, monitoring]
code: [desk/signals.py, desk/quality.py]
tests: [tests/test_quality.py]
tables: [signal_group, signal_run, reading, remark]
jobs: [signals, quality]
---
## In short

Every hour, code reads what happened in the conversations of the last 7 days and puts together what looks the same. It counts customers, not messages. It says what is seen, never the cause. People read examples and decide. It calls no model.

## The problem it solves

Tests only ask what somebody thought of. Real customers ask other things, and nobody can read all the conversations.

## How it works

| What is seen | When it appears |
|---|---|
| Nothing answers it | From the first customer |
| A rule refuses something and the customer does not accept it | From the first |
| Something was promised and nobody got it | From the first |
| A fault that somebody reported | From the first |
| The customer asks again about the same thing | From 3 customers |
| It does not understand | From 3 customers |
| A topic is opened and rarely used | From 10 conversations |

The groups with more customers are first.
### After a change
When a draft of the group is published, only what comes later is counted. If it goes on, it appears again.
### How many were solved without a person
A conversation seems solved if it ended without a person, a complaint or the same question again. To know if that is true, some are chosen by chance and somebody reads them.

## An example

Five customers ask in one week if they can pay with their watch, and no article says it. The group is called by the words that they share. Somebody presses **Propose an article**, and the draft begins with their questions.

## What it does not do

- It does not say why it happens. Two groups can have the same cause.
- The tests of the staff and the invented conversations do not count.
- With few conversations, it says that it is too soon to know.

## Where you see it

- In [What to fix](../screens/quality.md).
- In [Versions](../screens/versions.md), before and after a change.

## For whoever maintains it

- `LEAST` in `desk/signals.py` says from how many something appears.
- `mark` says if something has happened since the last time. If not, nothing is counted.
- The thread `quality` looks every 3,600<!-- = desk.signals.EVERY --> seconds which companies there are, and starts one called `signals` that counts each of them.
- `measure.py --conversations` makes invented ones, to see the page with data.
