---
title: History
summary: Everything that has reached customers, the last thing first.
also: [publications, releases, log, audit, what changed, versions]
pages: [history]
calls: [desk/history_list, desk/history_pieces]
code: ["web/app/(staff)/history/page.tsx", desk/versions.py]
tests: [tests/test_versions.py]
---
## In short

A list of every publication: what was changed, who wrote it, who signed it and when. It also has what was loaded or restored from the terminal. Use it to answer “since when do customers read this?”.

## Who can open it

Whoever may read content.

## What you see

<!-- history.rows -->Each publication says its title or who did it, the date, the number of its release and the reason. **In use** marks the one that customers get now.

<!-- history.pieces -->Open the count of pieces to see each one, with its version and what changed. They come 100 at a time.

<!-- history.pages -->If there are many publications, they go page by page.

## What you can do

| On the screen | What happens | Who may | Can it be undone? |
|---|---|---|---|
| **Department**, **Written or signed by**, **From**, **Until** <!-- history.filters --> | Shows only those publications. The address keeps the filters. | Whoever reads content | Yes, with **Remove the filters** |
| The title of a publication | Opens the review that was signed. | The same | It changes nothing |
| The name of a piece | Opens its versions. From there you can go back to an earlier one. | The same | It changes nothing |
| **Later ones**, **Earlier ones** | Goes to another page of the list. **See the last ones** returns to the first. | The same | It changes nothing |

## States and messages

| What you read | What it means |
|---|---|
| **No piece changed.** | It was published again as it was. |
| **Nothing with these filters.** | There are publications, but none like that. |
| **The filters of the address were removed.** | The link had a filter that makes no sense, such as a wrong date. |
| **Nothing has been published yet.** | Customers get no answers. |

## What happens next

Nothing changes from here. To undo a change, open the piece and use its versions: going back is also signed.

## Common questions

### A customer says that they read something else yesterday. Can that be?

Yes. A conversation keeps the text with which it began. Look at what was in use when they started.

### Why does a publication have no reason?

It was loaded from the terminal, where a note is optional.

## For whoever maintains it

- Each row is a row of `publication`, and each piece one of `piece_version`.
- `desk/versions.py` writes them whenever a release is activated, also from `load.py`.
- The filters of the address are checked by the server. A wrong one answers 400, and the page removes them.
