---
title: Compared with a vector RAG
summary: What changes when the content is found by a map and links, and not by likeness.
also: [rag, embeddings, vector search, semantic search, comparison, alternative]
code: [assistant/knowledge.py, explain.py]
tests: [tests/test_poc.py]
---
## In short

A vector RAG looks for the texts that are most alike to the question. This system lets the model choose a topic in a map, and links bring the rest. It is easier to explain and to correct, and it needs more order. Which one is right more often has not been measured.

## The problem it solves

The comparison is only fair with a vector RAG that does the same: the same rules, countries, languages and handover. What changes is one part, how the content is found.

## How it works

| | Vector RAG | This system |
|---|---|---|
| How it finds | The pieces with the closest vectors | The model opens a topic of the map |
| What comes with it | What is also alike | What somebody linked: rules, products, reasons |
| If nobody wrote the answer | It always returns something. A limit has to be chosen | No topic fits, and it can be said |
| If it goes wrong | A figure of likeness to look into | “It opened this topic”. A text is corrected |
| What it needs before | A vector for each piece | Topics with a good description |
| With a new piece | It can be found at once | It needs its topic |
| With thousands of topics | It does not change | It searches topics by words |

They are equal in what the gate does. A RAG with the same gate is just as safe.
### They can go together
A vector search could choose the topic, and the links would bring the rest. It is not built.

## An example

A customer asks if they can cancel. The rule is in one piece, and its exception for the first 14 days in another one. A search may bring the first and leave out the second. When the topic is opened, both come.

## What it does not do

- This page does not say that one is better. It has not been measured, and with other content the result may be another.
- The figures of the interactive tour are estimates from the length of the texts.

## Where you see it

- In the interactive tour of How it works, the same question goes through both.

## For whoever maintains it

- To measure it here: a column with the vectors, a search tool in place of `open_topic`, and the same tests for both.
- The figures of the tour are made by `explain.py` with the real pieces. Run it after changing them.
