---
title: Move, split or join
summary: How to put order in articles and topics without losing anything that they say.
also: [reorganise, merge, duplicate, move an article, split a topic, organise]
code: [desk/organise.py, desk/reorganising.py, "web/app/(staff)/drafts/[draft]/reorganise/page.tsx", "web/app/(staff)/drafts/[draft]/reorganise/forms.tsx"]
tests: [tests/test_organising.py]
tables: [draft_step]
---
## In short

You choose what goes where, and the page shows how it is left before you save. It says what will not be said any more and what is updated by itself. It is all in a draft, so customers notice nothing until somebody else signs it.

## When it begins

- A suggestion in Content says that an article answers two things, or that two say the same.
- The [topic map](../screens/topics.md) shows two topics that are too alike.
- A topic has grown too much.

## The way

| Step | Who | Where | Do customers notice? |
|---|---|---|---|
| 1. Choose what to do | Whoever may change all the pieces | The draft, “Move, split or join” | No |
| 2. Read what is left | The same person | The same page | No |
| 3. Say where each test goes | The same person | The draft | No |
| 4. Test it and ask for a signature | The same person | The draft | No |
| 5. Sign | Another person | The review | **Yes, when it is signed** |

## Step by step

### 1. Choose what to do
| You want to | What you say |
|---|---|
| **Move to another topic** | Which articles, and to which topic. It can be new. |
| **Split in two** | To which half each sentence, question and country goes. |
| **Join two** | Which one stays, and what each country keeps. |
| **Give a country its own answer** | The text of that country. |

When you split, **Propose a division** asks the AI. It costs money, and you change what you want.
### 2. Read what is left
The page puts what needs attention first:

- What will not be said any more.
- Which figures differ between the two articles.
- Which country is left without an answer.
- What is updated by itself, such as the links of other pieces.
### 3. Say where each test goes
The tests follow their article. If you split it, say to which half each one belongs. If you do not, the page asks you before you send it.
### 4 and 5. Test it and ask for the signature
As in [any change](change-an-answer.md). Look above all at whether each topic is still found.

## Where it can turn off

| What happens | What to do |
|---|---|
| A topic is left empty. | The page offers to remove it. |
| You may not change one of the pieces. | Ask its owner. You need permission for all of them. |
| Somebody changed the draft meanwhile. | Press **See it as it is now** and choose again. |
| You regret it. | **Undo this change** undoes the whole step. If you wrote something on top, it says first what would be lost. |

## How it ends

The pieces are in their new place. The first half of a division, and the one that stays when two are joined, keep their history. The other one keeps its own too, but it is not used any more.

## Time limits

| What | How long |
|---|---|
| To sign it | The same as [any change](change-an-answer.md) |

## For whoever maintains it

- `desk/organise.py` works out the result without saving it. `desk/reorganising.py` saves it in the draft as one step of `draft_step`.
- A step keeps what there was before, which is how it can be undone at once.
- `items.followed` moves the tests with their article when the change is published.
