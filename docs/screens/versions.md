---
title: Versions
summary: Each version of a piece, who signed it, whether it helped, and how to go back to one.
also: [history, compare, restore, rollback, undo, before and after, audit, export]
pages: [versions]
calls: [desk/version_list, desk/version_compare, desk/version_restore, desk/quality_effect, desk/trace_remark, desk/trace_export]
permissions: [audit]
tables: [piece_version]
code: ["web/app/(staff)/versions/[[...piece]]/page.tsx", web/parts/dates.tsx, web/parts/exporter.tsx, desk/versions.py]
tests: [tests/test_versions.py]
---
## In short

Every time that a piece is published, it gets a new version. This page lists them with who wrote and signed each one and whether it helped. You can compare two, and go back to an earlier one through a draft and a signature.

## Who can open it

Everybody with a permission in the company. You arrive with **Versions** from a piece of [Content](content.md) or from the [history](history.md).

## What you see

### The table

<!-- versions.table -->Each row says what changed and why, who wrote and signed it, how often its topic is found, and whether that improved.

- <!-- versions.in-use -->**In use** marks the version that customers get. **Removed** means that the piece ended there.
- <!-- versions.organised -->If the piece was moved, split or joined, a note says so and leads to the other one.

### From one version to another

<!-- versions.compare -->Choose two versions. You see what was removed and added, and what changes in each country.

### How we know whether it helped

<!-- versions.known -->The same phrases of customers are asked with both versions, with the same model. The page compares how many opened the right topic.

### In the conversations, before and after

<!-- versions.effect -->How many customers opened it, asked again or were passed to a person, in the 14 days before the version and the 14 after. The figures may have changed for other reasons.

### Next review

<!-- versions.dates -->Each version says before which day it had to be reviewed again.

## What you can do

| On the screen | What happens | Who may | Can it be undone? |
|---|---|---|---|
| **Go back to this one** <!-- versions.restore --> | Opens a draft with the text of that version. Customers notice nothing until it is signed. | Whoever may change the piece | Yes, discard the draft |
| “Show all” <!-- versions.all --> | The page begins with the first 20. This shows the rest. | Everybody | Nothing changes |
| **Stop now** <!-- versions.stop --> | Stops the piece at once, as in [Content](content.md). If it is stopped, **Emergency restore** is here too. | Whoever may stop it | Another person has to sign |
| **Export its history** <!-- versions.control --> | Gives a file with every version, its proof and its tests. | Independent control | Nothing changes |
| **Send the finding** | Notes something wrong for the owner of the piece. Nothing changes by itself. | Independent control | No |

## States and messages

| In “Did it help?” | What it means |
|---|---|
| **Better**, **Worse**, **Same** | The same phrases were asked with this version and with the one before. |
| **Not known yet** | It has not been tested, or not in the same way. The row says why. |
| **Starting point** | It is the first version, so there is nothing to compare it with. |
| “It says the same as the one in use” | There is no need to go back to it. |

## What happens next

The draft of an earlier version is like any other: it is tested, somebody signs it, and it becomes a new version. No version is ever deleted.

## Common questions

### Something is wrong right now. Do I go back from here?

If it does harm, press **Stop now** first. A stop needs one person and is immediate. Going back needs a signature.

### Why can I not go back to a version?

It may name something that no longer exists, or you may not have permission to change that piece.

## For whoever maintains it

- `piece_version` has a row for each piece that changes in a release. `loading.activate` writes them, whatever publishes the release.
- The comparison is worked out by `desk/versions.py` with the texts of both releases.
- `quality_effect` counts only conversations of customers, never those of the test bench.
