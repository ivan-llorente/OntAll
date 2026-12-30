---
title: Risk and signatures
summary: How code works out the risk of a change, and who has to sign it.
also: [approval, workflow, reviewers, high risk, author, separation of duties]
code: [desk/risk.py, desk/signing.py, desk/evidence.py]
tests: [tests/test_signing.py]
---
## In short

Code looks at what changes and says if the risk is low, medium or high, and why. The settings say how many people sign each one. Nobody signs what they wrote, and the AI signs nothing. A person can raise the risk, and nobody can lower it.

## The problem it solves

If whoever writes says how risky their change is, everything is low risk. And if everything needs the same signature, people sign without looking.

## How it works

| Risk | What takes a change there |
|---|---|
| High | A figure, a deadline, a requirement or a product term. A rule or an action. Something that begins or stops existing in a country |
| Medium | The meaning of an answer, or a new piece |
| Low | A typo, the description of a topic, or the words of the source |

A draft has the risk of its most serious piece. If a test gets worse, it is not low any more.
### Who signs
| What changes | Who signs first |
|---|---|
| Content | The owner of its department |
| The own text of a country | Whoever reviews that country |
| A policy, an action, or who looks at an incident | Risk and compliance |
| How much the chat does by itself | The owner of the actions |

One signature is enough at the start, whatever the risk. The [settings](settings.md) can ask for more, of different people.
### What makes a signature count
- Whoever wrote something in the draft cannot sign it.
- It is for exactly the text that was signed.
- If the author set aside a failure of an [invented customer](invented-customers.md), whoever signs has to say that they agree.
- If that person loses their permission before it is published, it does not count any more.
### Who is told
Some people do not sign and have to know: the owner, whoever reviews the country, and Risk if it is high.

## An example

Somebody changes “fourteen days” to “14 days”. Code sees that the figure is the same, so it is not high. Somebody else changes 14 to 15. It is high, and the review says “it changes 14 days to 15 days”.

## What it does not do

- It does not understand the meaning. It looks at figures, fields and links, and when in doubt it takes the higher risk.
- It does not sign because the time has passed. An overdue request only goes up in the inbox.

## Where you see it

- In the [draft](../screens/drafts.md), with the reasons and who can sign.
- In the [review](../screens/reviews.md) and the [inbox](../screens/inbox.md).

## For whoever maintains it

- `of_draft` in `desk/risk.py` gives the risk and its reasons. `figures` reads the figures, also in words.
- `positions` in `desk/signing.py` says how many signatures there are and of whom, and `key_of` with which permission somebody can.
- `desk/evidence.py` puts beside each sentence what proves it.
- The one who approves a high risk change says what proves each new sentence and before which day it has to be reviewed.
