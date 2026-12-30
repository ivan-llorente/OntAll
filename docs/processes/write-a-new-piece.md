---
title: Write a new article or topic
summary: How to add an answer that does not exist yet, so that the assistant finds it.
also: [new article, new topic, add content, create, missing answer]
code: [desk/drafts.py, "web/app/(staff)/drafts/new/page.tsx", "web/app/(staff)/drafts/[draft]/writing.ts"]
tests: [tests/test_drafts.py, tests/test_finding.py]
---
## In short

You write the question, the answer and its source in a draft. You check that the assistant finds it and does not mix it up with another. Then somebody else signs it. Customers get it when it is signed.

## When it begins

- Customers ask something that has no answer, and [What to fix](../screens/quality.md) shows it.
- A passage of a document has no piece, in the list of loose passages.
- Something new is offered.

Look for it first in [Content](../screens/content.md). If a similar article exists, it is better to change that one.

## The way

| Step | Who | Where | Do customers notice? |
|---|---|---|---|
| 1. Begin the draft | Whoever may write there | New draft, or the topic | No |
| 2. Write the answer and its source | The same person | The draft | No |
| 3. See if it is found | The same person | The draft | No |
| 4. Ask for a signature | The same person | The draft | No |
| 5. Sign | Another person | The review | **Yes, when it is signed** |

## Step by step

### 1. Begin the draft
Press **Write a new article here** in its topic. You can also press **Start writing** in [Drafts](../screens/drafts.md), and choose the department.

From What to fix, **Propose an article** opens it with what customers asked and a gap where the answer goes.
### 2. Write the answer and its source
- Write the question as customers would, not as the company calls it.
- Put the answer first and the conditions later.
- Say which document proves it.
- If you lack a fact, press **I am missing a fact**. The gap is seen, and it stops the publication.
- If something else is already said, a notice appears when you leave the field. [Choose which one is right](../mechanisms/disagreements.md): yours can be the new version of the other.
- If a country is different, [give it its own answer](a-country-says-it-differently.md).

If no topic fits, write a new one in the same draft. Its description says what it is for, because the assistant chooses the topic by reading it.
### 3. See if it is found
Press **Does it improve?**. It asks phrases of customers, with your draft and without it. It costs money. You see if the right topic opens, and if a neighbouring topic gets worse.

Invented customers also ask by themselves, a moment after you stop writing. Their replies are compared with your source, so a figure copied wrong or a forgotten condition can come up here. You choose what to do with each failure. See [Invented customers](../mechanisms/invented-customers.md).

If they are mixed up, see [Customers do not reach the right topic](wrong-topic.md).
### 4 and 5. Ask for the signature
It is the same as [Change what customers read](change-an-answer.md). A new article is a medium risk change at least.

## Where it can turn off

| What happens | What to do |
|---|---|
| It is already said in another article. | Press **Make mine the new version**, or discard the draft. |
| You do not know which one is right. | Press **I do not know, ask its owner**. |
| Nobody knows the fact. | Leave the gap, and ask the owner of the topic for the source. |
| Another topic opens instead of yours. | Make both descriptions different, in the same draft. |
| An invented customer does not get the right answer. | Correct the text, or say why the customer is wrong. |
| It describes something that the chat should do. | An article explains. To do it, an [action](change-a-rule.md) is needed. |

## How it ends

The article is published, and the assistant uses it in the conversations that begin from then on. Write also [a test](correct-a-test.md) that asks for it, so that nobody breaks it without noticing.

## Time limits

| What | How long |
|---|---|
| To sign it | The same as [any change](change-an-answer.md) |

## For whoever maintains it

- `desk/drafts.py` gives the new piece its id from the first name that you write. The id does not change later.
- The first part of the test looks only at which topic opens, so it is cheaper than the second.
- A new article without a topic is refused by `knowledge/check.py` when the release is built.
