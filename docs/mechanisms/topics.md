---
title: The map of topics
summary: How the assistant finds an answer without searching inside the texts.
also: [retrieval, routing, find, index, description, search]
code: [assistant/knowledge.py]
tests: [tests/test_finding.py, tests/test_poc.py]
kinds: [topic]
variables: [INDEX_LIMIT]
---
## In short

The assistant does not search in the articles. It reads a map with the name and the description of each topic and opens the one that fits. Code gives it the whole topic, with its rules and products. So a good description is what makes an answer be found.

## The problem it solves

A search by likeness always returns something, also when nobody has written the answer. It may bring the rule and leave out the exception. Here the assistant chooses between a few things that people wrote, and it can say that none fits.

## How it works

1. The map says, for each topic, its name, what it covers and which words customers use. It has no answers.
2. The model opens one topic, or two if both are likely.
3. Code gives the articles of that topic for that country, and what they are [linked](cards.md) to.
4. The model answers with that, or opens another one.

Topics that a country does not offer are not in its map.
### When there are many
Up to 150<!-- = assistant.knowledge.INDEX_LIMIT --> topics, the whole map goes to the model. Above that, it only gets the teams, and it looks for topics by their words. It searches in names and questions, never in answers.

## An example

There are two topics, “Card limits” and “Card fees”. A customer writes “it does not let me pay 600 €”. The first description says “payments refused because of the limit”, so it is opened. If it only said “Limits”, the assistant would have to guess.

## What it does not do

- If the wrong topic opens, the right answer is out of sight.
- It does not learn by itself which topic was right. A person improves the description.

## Where you see it

- In [How topics are found](../screens/finding.md), you test phrases of customers.
- In the [topic map](../screens/topics.md), you see which ones are too alike.
- In [Drafts](../screens/drafts.md), the page shows what the assistant will read of the topic.

## For whoever maintains it

- `Company.map` writes the map, and `Company.topic` gives what a topic has.
- `find_topics` uses the full-text search of PostgreSQL, over names, scope and questions.
- The variable `INDEX_LIMIT` changes the 150. It is read when the server starts.
- `sources_used` lets the model say what it used. Code only accepts pieces of the topics that it opened.
