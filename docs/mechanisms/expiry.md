---
title: Review dates
summary: How the content has a day before which somebody has to look at it again.
also: [expiration, stale content, freshness, review by, ttl]
code: [desk/expiry.py]
tests: [tests/test_expiry.py]
tables: [review_date, review_notice]
---
## In short

A piece can have a day before which somebody has to read it again. People are told in time. If nobody does it and it is high risk, the chat stops using it. To say that it is still correct needs a person other than the last one, and publishes nothing.

## The problem it solves

An answer was true when it was signed. A year later nobody knows. In most systems it goes on being used until a customer finds out.

## How it works

| Moment | What happens |
|---|---|
| 30, 7 and 1 day before | Whoever can review it is told |
| 7<!-- = desk.expiry.RISK_TOO --> days before | Risk is told too, if it is high risk |
| The day comes, and it is high risk | The chat stops using it, unless the settings say that it only warns |
| The day comes, and it is not | It says that it is overdue, and it is still used |
| Somebody says that it is still correct | It gets another date, and it is used again |

A high risk change cannot be approved without a date. In the others it is optional.
### By country
A country with its own text has its own date. If it expires in one, the others go on.

## An example

The fees of an account are reviewed every 6 months. In January nobody looks at them. On the day, the chat stops saying the figure and offers a person. The owner checks it against the price list and says that it is still correct. The chat says it again at once.

## What it does not do

- It does not look for whether the text has got old. It only reminds somebody.
- It does not put a date on what was already published without one. There is a list to give it.

## Where you see it

- In [Content](../screens/content.md) and in the [inbox](../screens/inbox.md), “Expiring soon”.
- In [A piece reaches its review date](../processes/review-date.md), step by step.

## For whoever maintains it

- The dates are in `review_date`, apart from the pieces. The last row of each piece and country counts.
- What has expired becomes a row of `stop`, so the chat has only one way of leaving something out.
- `due` does what the clock asks. The thread `scheduled` calls it.
