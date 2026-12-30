---
title: Pieces and their links
summary: The small parts in which everything that the assistant knows is written, and how they point to each other.
also: [cards, ontology, knowledge graph, content model, article, schema, kinds]
code: [knowledge/model.yaml, knowledge/check.py, assistant/loading.py]
tests: [tests/test_poc.py, tests/test_content.py]
kinds: [department, concept, product, service, reason, article, procedure]
tables: [card]
---
## In short

Everything that the assistant knows is in pieces: an article, a product, a rule, an action. Each kind has its own fields, and pieces name each other. So, when a topic is opened, what goes with it comes too, because somebody wrote the link and not because the words are alike.

## The problem it solves

In a long document, the answer, its exceptions and the rule are in different pages. If the assistant finds one and not the others, it gives half an answer.

## How it works

| Kind | What it says | For example |
|---|---|---|
| Department | Who looks after something, and when | Customer care |
| Concept | What a thing is, and its data | A direct debit |
| [Topic](topics.md) | A group of articles that go together | Fees of the account |
| Article | The answer to a question | How much a transfer costs |
| Product | What is offered, with its terms | An account |
| Service | Where and when people are attended | The telephone line |
| Reason | Why something happened, and how to say it | A payment refused by its limit |
| Procedure | The steps for the staff. Customers never get it | How to attend a theft |
| [Policy](policies.md) | A rule that code checks | It can be returned within 56 days |
| Action | Something that can be done | Return a direct debit |
| [Escalation](signals-escalation.md) | When a person has to come in | A scam that is happening now |
| [Incident](who-looks.md) | Something that happens and that somebody has to look at | Two documents do not agree |
| [Role](who-looks.md) | What somebody answers for, and what they resolve | Risk and compliance |
| [Review](who-looks.md) | Who looks at an incident, and where | Risk decides when two documents do not agree |
### The links
An article says its topic and its concepts. An action says its policies and on which concept it acts. A reason says which actions can solve it. From one topic, code follows these links and brings what is needed.
### The checks
Nothing is loaded or published if a link goes nowhere, a field is missing or a country is left without an answer. Code looks at it in each country.

## An example

A customer asks why their payment was refused. Their data have a code. The reason with that code says what happened in words, and which action can solve it. The assistant explains it and offers the action, without having to look for either.

## What it does not do

- It does not know if what a piece says is true. Somebody signs it.
- A piece that nobody has linked does not arrive by chance. It has to be in a topic, or be named by something that is.

## Where you see it

- In [Content](../screens/content.md), each piece shows what it is linked to.
- In [Drafts](../screens/drafts.md), you change its fields.
- In the tour of How it works, the graph shows all of them.

## For whoever maintains it

- `knowledge/model.yaml` has the kinds, their fields and which ones are internal. It says nothing of any company.
- `knowledge/check.py` reads the pieces and says what is wrong in words. It never opens the database.
- In the database, `card` has each piece once for each country and each reader, as that reader gets it.
- To add a kind, see the guide to add a kind of piece.
