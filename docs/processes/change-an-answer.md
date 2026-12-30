---
title: Change what customers read
summary: From noticing that an answer could be better to seeing whether the change helped.
also: [edit content, publish, sign, article, wording, draft, approve, correct]
code: [web/parts/signature.tsx, web/parts/improve.tsx, "web/app/(staff)/reviews/[[...draft]]/page.tsx", desk/drafts.py, desk/testing.py, desk/full_check.py, desk/signing.py, desk/publishing.py, desk/scheduled.py]
tests: [tests/test_drafts.py, tests/test_testing.py, tests/test_full_check.py, tests/test_signing.py]
settings: [signatures.content.low, signatures.content.medium, signatures.content.high, signatures.country]
calls: [desk/draft_ask, desk/draft_withdraw, desk/draft_risk, desk/draft_raise_risk, desk/draft_alone, desk/review_get, desk/review_decide]
tables: [signature, signature_request, signature_needed]
---
## In short

You write the change in a draft, test it, and ask for a signature. Somebody else signs it. Customers get it when the last signature is given, or on the day that you chose. Until then they notice nothing.

## When it begins

Any of these can begin it:

- Somebody reads an article in Content and sees that it could be better.
- A report, a failed test or a problem of What to fix leads to **Create a draft**, in the [inbox](../screens/inbox.md).
- A document has a new version and a sentence has lost its proof.
- A piece reaches its review date and is not correct any more.

## The way

| Step | Who | Where | Do customers notice? |
|---|---|---|---|
| 1. Write | Whoever proposes | The draft | No |
| 2. Test | The same person | The draft | No |
| 3. Full check, if it is needed | The same person | The full check of the draft | No |
| 4. Ask for a signature | The same person | The draft | No |
| 5. Decide | Somebody who did not write it | The review | **Yes, if it is approved** |
| 6. See whether it helped | Anybody who reads content | Versions | No |

## Step by step

### 1. Write the change

Open the article in Content and press **Change**. A draft opens, and it saves by itself.

You can write it by hand. You can also say what you want in **Ask for a change**: the AI proposes a text, and you use it or not. It costs money.

If you lack a fact, press **I am missing a fact**. It leaves a visible gap in the text. A draft with a gap cannot be sent, so nobody publishes something invented.

### 2. Test it

Press **Does it improve?**. The same questions are asked with what is published and with your draft. It costs money.

You see whether the right topic opens, whether the reply is right, and whether other topics got worse. If something gets worse, try another wording or explain why you accept it.

### 3. Do the full check

It repeats all the tests with your draft. It is always needed for medium and high risk. With low risk, it is only needed if the change affects how things are found. It costs money.

Each question is asked 3<!-- = settings.tests.repeat_check --> times, unless your company has another setting. If a critical question gets worse, the draft cannot be sent. Any other loss needs a reason.

### 4. Ask for a signature

If the change touches an article, [invented customers](../mechanisms/invented-customers.md) ask first. If one does not get the right answer, you correct the text or say what to do. It costs money.

Write **Why you make this change** and press **Ask for a signature**. Whoever signs reads your reason, and it stays in the history.

Code works out the risk, and says why:

| Risk | For example | Signatures at the start |
|---|---|---|
| Low | A typo, or the description of a topic | 1<!-- = settings.signatures.content.low --> |
| Medium | The meaning of an answer, or a new article | 1<!-- = settings.signatures.content.medium --> |
| High | A figure, a deadline or a requirement | 1<!-- = settings.signatures.content.high --> |

A person can raise the risk with **I see more risk**. Nobody can lower it.

### 5. Somebody else decides

The proposal waits in the [inbox](../screens/inbox.md) of whoever can sign it. They see the text before and after, sentence by sentence, and the result of the tests.

| Button | What happens |
|---|---|
| **Approve** | It counts as a signature. The last one publishes the change. |
| **Edit** | They change the text. They are now an author too, so somebody else has to sign. |
| **Send back** | It returns to you with a reason, and you can go on writing. |
| **Reject** | It ends here, with a reason. |

With high risk, whoever signs says what proves each new sentence. A sentence without a source cannot be approved. They also say before which day it has to be reviewed again.

### 6. See whether it helped

**Versions** compares the same phrases with the text of before and with the new one. It also compares the conversations of the 14<!-- = desk.signals.AROUND --> days before the change with those of the 14<!-- = desk.signals.AROUND --> days after.

If it did not help, go back to an earlier version. That is a draft too, and it follows these same steps.

## Where it can turn off

| What happens | What to do |
|---|---|
| You edit the text after testing it. | Test it again. |
| Somebody published another change meanwhile. | Test it again: it was compared with an earlier version. |
| You edit the text after asking for a signature. | The request is withdrawn. Ask again. |
| Nobody can sign it. | Ask whoever gives permissions. The inbox says **Nobody can now**. |
| A reserved question gets worse. | You cannot read it. Quality sends you a hint. |
| The chosen day comes, and the change does not fit any more. | It is not published. It returns to you, and the inbox says why. |
| Customers are getting something wrong right now. | Do not wait for this process: stop the piece in Content. |

## How it ends

The change is published as a new release. Customers who begin to write from then on get the new text. A conversation that was already open keeps the text with which it began.

These people are told, although they did not sign: the owner of the department, whoever reviews an affected country, and Risk if it is high risk.

It can also end without publishing: rejected, or discarded by whoever wrote it.

## Time limits

| What | How long |
|---|---|
| To sign a high risk change | 1<!-- = settings.due.high --> working day |
| To sign a medium risk change | 2<!-- = settings.due.medium --> working days |
| To sign a low risk change | 5<!-- = settings.due.low --> working days |
| To publish what was signed for a day | A few minutes after the day begins, while the server is on |

Nothing is approved because its time has passed. It only goes up in the inbox.

## For whoever maintains it

- The states of a draft are `open`, `returned`, `in_review`, `scheduled`, `published`, `rejected` and `discarded`.
- `desk/risk.py` works out the risk. `desk/signing.py` says who can sign and in which order, from the settings `signatures.*`.
- For content, the owner of the department signs, then the country, then Risk. For the text of one country, the country signs first.
- `testing.ready` and `full_check.ready` say whether a draft can be sent. The page shows their reasons as they are.
- `desk/publishing.py` makes a release with what is published now and the edits of the draft, in one transaction.
- `desk/scheduled.py` looks every 300<!-- = desk.scheduled.EVERY --> seconds for what was signed for today, in the time zone of the company.
