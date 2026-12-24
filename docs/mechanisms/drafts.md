---
title: Drafts
summary: How content is changed and tested without customers noticing.
also: [edit, branch, preview, unpublished, changes, autosave]
code: [desk/drafts.py, desk/testing.py]
tests: [tests/test_drafts.py, tests/test_testing.py]
---
## In short

A draft is a list of changes on top of what is published. It is not a copy of everything. It can have several pieces, which are published together or not at all. To test it, a release is built that no customer gets. When it is signed, its changes go into the next release.

## The problem it solves

If changing a text and publishing it were the same thing, every test would be done with customers. And if a draft were a copy of everything, two drafts would undo each other.

## How it works

| What | How it is |
|---|---|
| What it keeps | The pieces that change, whole, and the one from which each change began |
| Saving | By itself, also when it is half done. It does not ask for it to be right |
| Testing | It builds a release of that text, and asks the same questions with it and with what is published |
| Editing after the test | The test does not count any more. If the text goes back to what it was, it counts again |
| Editing after asking for a signature | The request is withdrawn |
### Two people at once
Each save says which version it had read. If somebody has saved meanwhile, nothing is lost: the page shows both and asks which stays.
### Another draft was published first
If it changed the same piece, the draft asks what to do with it. If it changed others, the draft goes on top of the new ones, and is tested again.

## An example

A draft changes an article and the description of its topic. On its own, the new article would not be found. On its own, the new description would promise something that is not there. They are signed and published together.

## What it does not do

- A draft is not private. Others can see that it exists, so that two people do not write the same.
- It does not reserve a piece. Two drafts can change it, and the second one has to decide.

## Where you see it

- In [Drafts](../screens/drafts.md), where you write.
- In [Reviews](../screens/reviews.md), where somebody else reads it.

## For whoever maintains it

- `draft_edit` has the changes, with `base` for the piece from which each one began. `draft_author` has everybody who wrote.
- `cards_with` in `desk/drafts.py` puts the changes on top of a release. The page, the test and the publication use the same function.
- `testing.fingerprint` is the mark of a text. A result counts while the mark is the same.
