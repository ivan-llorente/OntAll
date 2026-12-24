---
title: From documents to pieces
summary: How the AI writes drafts from documents, and how code makes sure that nothing is invented.
also: [extraction, ingestion, provenance, proof, passages, hallucination]
code: [desk/reading.py, desk/extracting.py, desk/proving.py, desk/settling.py]
tests: [tests/test_extracting.py, tests/test_sources.py]
tables: [passage, passage_read, extraction, evidence, source_card]
commands: [ingest.py]
---
## In short

A document is cut into passages. The AI says what each one is about and writes pieces from them. Then code checks sentence by sentence that the figures, dates, names and countries are in the passages. What is not proved is replaced by a gap. A person signs what is left.

## The problem it solves

An AI writes well also when it does not know. A reader does not notice a figure that is not in the document, because the sentence sounds right.

## How it works

1. **Read.** Code turns the file into passages: a paragraph, a row, a message. Each one knows its place.
2. **Hide.** The data of customers are replaced by a mark, before anything is saved.
3. **Understand.** The AI says what each passage is about, for whom, in which country and from when.
4. **Write.** For each topic, the AI writes the pieces with their passages in front, and what already exists.
5. **Prove.** Code compares each sentence with its passages.
6. **Tell.** Each passage ends used, set aside with a reason, or without a place, for a person to decide.
### What code checks
| It looks at | If it fails |
|---|---|
| Figures, amounts and dates | A gap goes in their place |
| Names and countries | The sentence goes out, or only to that country |
| What only the staff may know | It never goes in a public text |
| The weight of the document | A signal proves nothing |
### Stopping and going on
What the AI has answered is kept. If it stops, it goes on without paying again.

## An example

A manual says “cards are sent in 5 days”. The AI writes “your card arrives in 7 days”. Code looks for the 7 in the passage and does not find it. A gap goes in its place, and the person who reviews the draft sees it.

## What it does not do

- It does not understand images. A page without text is pointed out.
- It does not know if the document is right. That is why it has a weight, and a person signs.
- It does not know every name of a person. Whoever loads the document looks before saving it.

## Where you see it

- In [Sources](../screens/sources.md), sentence by sentence.
- In the terminal, with `ingest.py`, which does the same. With `--check` it measures how well it does it.

## For whoever maintains it

- `desk/proving.py` uses no model. `Proof` says what some passages prove.
- `evidence` keeps, for each sentence, its passages. It is what shows the proof in the reviews.
- `Assembler` in `desk/extracting.py` turns what the model says into pieces, and notes what it took out.
- The options of `ingest.py` are `--source`, `--topic`, `--check`, `--again` and `--as`.
