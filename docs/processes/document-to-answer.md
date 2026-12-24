---
title: From a document to a published answer
summary: How the text of a document becomes answers that customers get, and who checks each step.
also: [source, upload, load a document, extraction, pieces, publish, gap, passage]
code: [desk/sources.py, desk/extracting.py, desk/settling.py, "web/app/(staff)/sources/turn.tsx", "web/app/(staff)/sources/review/[topic]/page.tsx", "web/app/(staff)/sources/loose/page.tsx"]
tests: [tests/test_sources.py, tests/test_extracting.py]
---
## In short

You load a document and say how much it weighs. The AI writes drafts from it, topic by topic. You check them against the document, and another person signs. Only then do customers get the answers. The AI publishes nothing.

## When it begins

Somebody has a document that customers should benefit from: conditions, a manual, an internal guide or a set of tickets.

To bring the documents of a whole company at once, see [Bring a new company](bring-a-company.md).

## The way

| Step | Who | Where | Do customers notice? |
|---|---|---|---|
| 1. Load it | Whoever may add sources | Sources | No |
| 2. Say how much it weighs | The owner of its department | The page of the source | No |
| 3. Turn it into pieces | The owner of its department | The page of the source | No |
| 4. Check what came out | The owner, or who writes there | The review of the topic | No |
| 5. Sign it | Another person | The review of the draft | **Yes, when it is signed** |
| 6. Try it | Anybody | The test bench | No |

## Step by step

### 1. Load it
In [Sources](../screens/sources.md), press **Add a source** and choose the file, or paste the text. **Read it** shows the passages that the program found, without calling the AI.

If there are customers' data, hide them. A document with data of customers can only be “Signal only”, and its file is not kept.
### 2. Say how much it weighs
| Weight | What it does |
|---|---|
| “Rules” | It wins if other documents say something else. |
| “Helps” | It is used if no document that rules says the opposite. |
| “Signal only” | Nothing is written from it. It shows what customers ask and how they say it. |

Without a weight, a document is not used at all.
### 3. Turn it into pieces
Press **Turn into pieces**. The page says how much there is to read and about how much it costs. The AI writes one draft for each topic, and notes which passage proves each sentence.

What the documents do not say is left as a visible gap. Nobody invents it.
### 4. Check what came out
Go topic by topic. Each sentence has its passage beside it.

- If two documents do not agree, [choose which one is right](documents-that-disagree.md).
- If there is a gap, find the fact and its source, or take the sentence out.
- If a sentence is badly said, press **Change it**.
- If a passage has no place, decide about it in the list of loose passages.

Then ask for the signature. If only some pieces wait for an answer, set them apart and send the rest.
### 5. Somebody else signs
From here it is a change like any other, with its tests and its signature. See [Change what customers read](change-an-answer.md).
### 6. Try it
Ask in the [Test bench](../screens/bench.md) what a customer would ask. You see the answer and which pieces were used.

## Where it can turn off

| What happens | What to do |
|---|---|
| It stops halfway. | Press the button again. It goes on where it was, and does not pay twice. |
| A page of the document has no text. | It may be an image. Paste what it says. |
| A gap is left in a piece. | It cannot be sent until the fact is there. |
| The only person who can sign has written in the draft. | Ask the access administrator for another signer. |
| The document describes a rule or an action. | The assistant does not carry it out by itself. Somebody has to write its conditions. |

## How it ends

The answers are in a new release, and each sentence keeps the passage that proves it. Customers who begin to write from then on get them.

If the document changes one day, the program knows which answers it touches. See [A document has a new version](new-version-of-a-document.md).

## Time limits

| What | How long |
|---|---|
| To sign what came out | The same as [any change](change-an-answer.md) |
| To give a weight or settle a clash | None. The pieces wait |

## For whoever maintains it

- `desk/reading.py` reads the files and cuts them into passages. `desk/hiding.py` finds the data to hide.
- `desk/extracting.py` does the reading and the writing, in calls that are kept. That is why going on does not pay twice.
- `desk/proving.py` checks in code that each sentence has a passage and that its figures are in it.
- The same can be done from the terminal with `ingest.py`, which writes the same drafts.
