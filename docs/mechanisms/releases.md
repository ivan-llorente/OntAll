---
title: Releases
summary: How everything that customers get changes at once, and how it is possible to go back.
also: [publish, version, rollback, snapshot, deploy content, history]
code: [assistant/loading.py, desk/publishing.py, desk/versions.py, desk/scheduled.py]
tests: [tests/test_releases.py, tests/test_versions.py]
tables: [release, publication]
jobs: [scheduled]
---
## In short

A release has all the pieces that customers get at a moment. To publish is to build another one, whole and checked, and to change to it in one step. An open conversation goes on with the one with which it began. Earlier releases are kept, so it is always known what somebody read.

## The problem it solves

If the pieces changed one by one, for a moment there would be a new answer with the old rule. And if an answer changed in the middle of a conversation, the assistant would contradict itself.

## How it works

1. The changes of the draft are put on top of what is published now.
2. Everything is checked, in each country.
3. The new release is saved, in one transaction. If something fails, nothing has happened.
4. New conversations use it.
5. Each piece that changed has a new version.
### Where a release comes from
| Origin | Who |
|---|---|
| A signed draft | The console |
| The files of the company | `load.py`, in the terminal |
| An earlier release | `load.py --use`, in the terminal |
### Signed for a day
The draft waits signed. The server looks at the clock every 300<!-- = desk.scheduled.EVERY --> seconds and publishes it when its day begins. If it does not fit any more, it goes back to its author.
### What does not wait for a release
What is [stopped](stops.md), the [autonomy](autonomy.md) and the [settings](settings.md) count at once, also in open conversations.

## An example

At 10:00 a customer asks about a fee. At 10:05 the fee changes. At 10:07 the customer asks again in the same conversation, and reads the same as before. Whoever begins at 10:08 reads the new one.

## What it does not do

- It does not correct what was already said to somebody.
- `load.py` does not undo what people changed in the console. It stops and says so.

## Where you see it

- In [Versions](../screens/versions.md), piece by piece.
- In [History](../screens/history.md), every publication.

## For whoever maintains it

- `activate` in `assistant/loading.py` is the only way of publishing. Always give it `how`, or it is taken as somebody who chose it in the terminal.
- `release` has the documents of a release, and `card` its pieces. `piece_version` and `publication` have the history.
- Whoever publishes waits for the turn of the one before, so two never mix.
- The thread `scheduled` publishes what is for today and also moves the review dates.
