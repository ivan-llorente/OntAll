---
title: A document has a new version
summary: How to bring the new text of a document and correct only the answers that it touches.
also: [update a source, new conditions, valid from, proof, replace, obsolete]
code: [desk/updating.py, desk/scheduled.py, "web/app/(staff)/sources/affected.tsx", "web/app/(staff)/sources/turn.tsx"]
tests: [tests/test_clashes.py, tests/test_sources.py]
---
## In short

You add the new text to the document that you already had. The page says which passages changed and which pieces rest on them. The AI writes only those again, in drafts. Another person signs them, today or for the day when the new text begins to count.

## When it begins

A document that is already in Sources has changed: new conditions, another price or a corrected page.

If it is a different document that takes the place of another one, load it as new and choose the old one in “Does it replace another source?”.

## The way

| Step | Who | Where | Do customers notice? |
|---|---|---|---|
| 1. Load the new text | Whoever may add sources | The page of the source | No |
| 2. See what it touches | The owner of the department | The page of the source | No |
| 3. Write those pieces again | The owner of the department | The page of the source | No |
| 4. Check and ask for a signature | The same person | The drafts | No |
| 5. Sign | Another person | The review | **Yes, that day or the chosen one** |

## Step by step

### 1. Load the new text
Open the document in [Sources](../screens/sources.md) and press **Add a version**. Say from which day it is valid. Before you save, you see which passages are new, which changed and which are not there any more.
### 2. See what it touches
The page lists the pieces that rest on a passage that changed. There are three cases:

| What happened | What you do |
|---|---|
| Only the place in the document changed | The link is corrected. It costs nothing. |
| The text changed | The AI writes the piece again. It costs money. |
| No text changes, but a sentence has lost its proof | Press **Tell their owners**. |
### 3. Write those pieces again
The button says how many pieces there are. You get drafts with the text before and after. The rest of the content is not touched.
### 4. Check and ask for a signature
Read each change beside its passage. If the new version says something different from another document, [settle it first](documents-that-disagree.md).
### 5. Sign, also for later
If the new text is valid from a later day, the drafts can be signed now. They are published when that day begins, in the time zone of the company.

## Where it can turn off

| What happens | What to do |
|---|---|
| Somebody changed the same piece before the day came. | The draft is not published. It returns to its author, and the inbox says why. |
| A piece is left without any proof. | Find another source for it, or ask to remove it. |
| The new version brings something that no piece says. | Use **Turn into pieces**, or the list of loose passages. |
| You loaded the wrong file. | Add another version with the right one. |

## How it ends

The pieces rest on the new version. The earlier one stays as history, and you can still see what each piece rested on that day.

## Time limits

| What | How long |
|---|---|
| To publish what was signed for a day | A few minutes after the day begins, while the server is on |
| To sign | The same as [any change](change-an-answer.md) |

## For whoever maintains it

- `desk/updating.py` compares the passages of the two versions and says what each piece loses.
- `desk/scheduled.py` publishes what was signed for a day. It looks every 300<!-- = desk.scheduled.EVERY --> seconds.
- A scheduled draft is checked again before it is published. If a piece is not the one that was signed, it goes back.
