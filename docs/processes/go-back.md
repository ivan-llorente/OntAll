---
title: Go back to an earlier version
summary: How to publish again a text that customers got before.
also: [undo, restore, rollback, previous version, history]
code: [desk/versions.py, "web/app/(staff)/versions/[[...piece]]/page.tsx", web/parts/dates.tsx, web/parts/exporter.tsx]
tests: [tests/test_versions.py]
---
## In short

Choose the earlier version and press **Go back to this one**. It opens a draft with that text. You test it, another person signs it, and customers get it again. If it is harming somebody now, stop the piece first.

## When it begins

A change did not help, or it made something worse. You see it in “Did it help?”, in What to fix, or because somebody reports it.

## The way

| Step | Who | Where | Do customers notice? |
|---|---|---|---|
| 0. Stop it, if it does harm | Whoever may stop it | Content or Versions | **Yes, at once** |
| 1. Choose the version | Whoever may change the piece | Versions | No |
| 2. Test it and ask for a signature | The same person | The draft | No |
| 3. Sign | Another person | The review | **Yes, when it is signed** |

## Step by step

### 0. Stop it, if it does harm
Do not wait for the draft. See [Stop something at once](emergency-stop.md). There is also a faster way to go back there: **Emergency restore**.
### 1. Choose the version
Open the piece in [Content](../screens/content.md) and press **Versions**. Each version says what changed, who wrote it, who signed it and whether it helped.

Press **Go back to this one**. The draft has the text of that version, on top of what is published now.
### 2 and 3. Test it and sign
As in [any change](change-an-answer.md). Say in the reason why you go back.

## Where it can turn off

| What happens | What to do |
|---|---|
| “It says the same as the one in use” | There is nothing to go back to. |
| The earlier version cites a document that was replaced. | Look at whether it is still true before you ask for the signature. |
| Other pieces changed with that one. | Open them in the same draft, with “Add another piece”. |
| You want to go back completely, with all the pieces. | It is done from the terminal, with `load.py --use`. |

## How it ends

A new version, with the text of the earlier one. The history is not rewritten: you see both the change and the way back.

## Time limits

| What | How long |
|---|---|
| To sign | The same as [any change](change-an-answer.md) |
| **Emergency restore** | At once, when whoever is on call signs it |

## For whoever maintains it

- `desk/versions.py` compares versions and builds the draft from `piece_version`.
- Going back is a new release. `load.py --use` activates an old one as it was, with all its pieces, and skips the signature.
- A conversation keeps the release with which it began, before and after.
