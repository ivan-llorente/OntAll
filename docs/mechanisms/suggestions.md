---
title: Suggestions
summary: How code finds what could be better in the content, without an AI and without changing anything.
also: [duplicates, overlap, contradictions, quality of content, topic map, twins]
code: [desk/suggesting.py, desk/suggestions.py]
tests: [tests/test_suggestions.py]
tables: [suggestion, suggestion_run, twin]
jobs: [suggestions]
---
## In short

After each publication, code reads all the content and points out what looks wrong: two answers that say the same, figures that do not agree or a description that falls short. It counts words, so it can say what it saw. It changes nothing: a person opens a draft or says that it is fine.

## The problem it solves

With hundreds of articles, nobody remembers that the same thing is written in two places. One day somebody changes one and forgets the other.

## How it works

| It sees | Why it matters |
|---|---|
| Two articles with the same question and different figures | One of them tells customers something false |
| Two linked articles that do not match any more | Somebody changed only one |
| Two topics with articles that look alike | The assistant may open the wrong one |
| Two answers that say the same | One day only one will be changed |
| An article that answers two things | It is hard to find and to correct |
| A description that does not mention many of its articles | They will not be found |
| An answer that is too short | The customer has to guess |
| A figure without a source | Nobody can check it |

The first ones of the list are shown first, because they may tell something false.
### Two articles that have to be the same
You can link them. If a change makes their figures different, whoever signs it sees it.

## An example

One article says that a transfer takes 1 day, and another says 2. They are asked almost in the same way. The page puts them side by side, with the words that they share.

## What it does not do

- It does not understand the text. Two answers can say the same with other words, and it does not see it.
- The thresholds were chosen with the invented bank. With other content they may point out too much or too little.

## Where you see it

- In [Content](../screens/content.md), as suggestions.
- In the [topic map](../screens/topics.md), topic by topic.

## For whoever maintains it

- Each threshold is in `LEAST` of `desk/suggesting.py`, with its reason.
- They are worked out once for each release, in the thread `suggestions`. Publishing does not wait for it.
- What somebody sets aside stays so while what the rule read does not change.
