---
title: A piece reaches its review date
summary: What happens when the date comes on which somebody has to look at a text again.
also: [expiry, expired, still correct, renew, out of date, review by]
code: [desk/expiry.py, web/parts/dates.tsx, "web/app/(staff)/content/[[...piece]]/undated.tsx", "web/app/(staff)/inbox/expiring.tsx", web/screens/review-dates.js]
tests: [tests/test_expiry.py]
settings: [review.high, review.medium, review.when_expired]
---
## In short

Each piece may have a day before which somebody has to look at it again. The page tells whoever can do it 30 days before. If it is still correct, they say so and give another date. If a high risk piece expires, the chat stops using it, unless the settings say otherwise.

## When it begins

By itself, when the date comes near. The notice appears in the [inbox](../screens/inbox.md), in “Expiring soon”.

## The way

| Step | Who | Where | Do customers notice? |
|---|---|---|---|
| 1. Read it and check it against its source | Whoever could sign it, and not the one who did it last time | Inbox, or Content | No |
| 2a. Say that it is **Still correct** | The same person | The same place | No |
| 2b. Or change it | Whoever may change it | A draft | **Yes, when it is signed** |

## Step by step

### 1. Read it and check it
Open the piece and its source. Look above all at figures, dates, links and conditions.
### 2a. It is still correct
Press **Still correct**, say what you checked it against and choose the next date. The text stays as it is, and nothing is published. You can do it with several pieces at once in “Without a review date”.

The page proposes 6<!-- = settings.review.high --> months for high risk and 12<!-- = settings.review.medium --> for medium. A date can be 5 years away at most.
### 2b. It has changed
Press **Change it**. It opens a draft, and it goes on as [any change](change-an-answer.md). When it is signed, it gets a new date.

## Where it can turn off

| What happens | What to do |
|---|---|
| Nobody looks at a high risk piece in time. | The chat does not use it any more. It says a text for these cases and offers a person. |
| Nobody looks at another kind of piece. | It says **Overdue**, and the chat goes on using it. |
| You signed it the last time. | Somebody else has to look at it. The page says who can. |
| Many pieces of a topic expire on the same day. | The page warns you. Choose different days. |

## How it ends

The piece has a new date, and its history says who checked it and against what. If the chat had stopped using it, it uses it again at once.

## Time limits

| What | How long |
|---|---|
| Notices before the date | 30, 7 and 1 day before |
| Risk is told too, if it is high risk | 7<!-- = desk.expiry.RISK_TOO --> days before |
| Next review of a high risk piece | 6<!-- = settings.review.high --> months, unless you choose another date |
| Next review of a medium risk one | 12<!-- = settings.review.medium --> months, unless you choose another date |

## For whoever maintains it

- The date is `review_by`, apart from the text, so a new date is not a new version.
- `desk/expiry.py` sends the notices and says what the chat must leave out. It looks at the date when it answers, so nothing has to run at midnight.
- `review.when_expired` is `stop` or `warn`. It only affects high risk pieces.
