---
title: Two documents do not agree
summary: Who decides which value is right when two documents contradict each other.
also: [clash, contradiction, conflict, which one is right, risk]
code: [desk/clashes.py, web/parts/clash.tsx]
tests: [tests/test_clashes.py]
calls: [desk/clash_list]
---
## In short

When two documents give different values for the same thing, the page asks which one is right. The owner of the department chooses, or asks whoever looks at contradictions. In the invented companies that is Risk. Until somebody answers, the pieces that say it cannot be sent to be signed. So customers never get both answers.

## When it begins

The AI is turning documents into pieces and finds the same fact with two values. For example, one document says 14 days and another says 30.

It can also begin with a new version of a document.

## The way

| Step | Who | Where | Do customers notice? |
|---|---|---|---|
| 1. See both values | The owner of the department | The review of the topic | No |
| 2. Choose, or ask Risk | The owner of the department | The review of the topic | No |
| 3. Answer, if it was asked | Risk and compliance | Their inbox | No |
| 4. Go on with the draft | Its author | The draft | **Yes, once it is signed** |

## Step by step

### 1. See both values
The review of the topic in [Sources](../screens/sources.md) shows each value, the sentence that says it, its document and how much it weighs.
### 2. Choose, or ask Risk
| What you do | What happens |
|---|---|
| Press a value | It is written in every piece that says it. |
| Press the value of a document that weighs less | You also choose a document that supports it, and Risk is told. |
| Press **I do not know, ask** and the role, such as Risk and compliance | They get the question, and the pieces wait. |

If the pieces wait and the rest is ready, set them apart in another draft.
### 3. Risk answers
The question is in their [inbox](../screens/inbox.md). They open it and choose in the same way.
### 4. Go on with the draft
The pieces already say the value that was chosen. From here it goes on as [any change](change-an-answer.md).

## Where it can turn off

| What happens | What to do |
|---|---|
| Somebody answered before you. | Press **See how it is now**. |
| Both are right, each in its country. | Do not choose one. Write [the text of each country](a-country-says-it-differently.md). |
| The one that contradicts is only a signal, such as a ticket. | Nothing changes. It is shown so that the department knows that somebody does it another way. |
| The AI did not see a contradiction. | It is not shown. Whoever signs reads each sentence with its passage. |

## How it ends

One value is left. The page keeps who decided it, when, and which document supports it. You can change the answer until one of those pieces is signed.

## Time limits

| What | How long |
|---|---|
| To answer | None. Until then the pieces cannot be sent |

## For whoever maintains it

- A clash belongs to a question, not to a piece, so one answer corrects them all.
- `desk/clashes.py` finds them, keeps the answer and writes the value in the drafts.
- The weight of a document suggests which one wins. It never decides alone.
