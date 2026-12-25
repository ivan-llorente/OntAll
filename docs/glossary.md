---
title: Glossary
summary: The words that the web and this documentation use, and what each one means.
also: [words, terms, vocabulary, meaning]
---
## What the assistant knows

| Word | What it means |
|---|---|
| OntAll | The name of this product. It joins ontology and all: any company can bring its own content. |
| Ontology | The pieces, the topics and the links between them: what the assistant knows, in order. |
| Knowledge graph | The same pieces seen as a network: each one leads to those it depends on, and the assistant follows those links. It is kept in PostgreSQL, without a graph database. |
| Piece | The smallest thing that is signed and published: an answer, a rule, an action. In the code it is a card. |
| Article | A piece with a question and its answer. |
| Topic | A group of articles that the chat opens together. |
| Policy | A rule that code checks before an action runs. |
| Action | Something that the assistant can do, such as returning a direct debit. |
| Procedure | The steps that a human agent follows. |
| Source | A document of the company from which pieces come. |
| Demand | Something that the company asks of the work that is built. The chat never uses it. |
| Country | Where the customer belongs. In the code it is a market. |

## How content changes

| Word | What it means |
|---|---|
| Draft | A change that is being written. Customers do not see it. |
| Risk | Low, medium or high. Code works it out, and a person can only raise it. |
| Signature | The yes of a person who did not write the change. |
| Release | Everything that is published at one moment. A conversation keeps the one it began with. |
| Version | One state of one piece. Going back means publishing an earlier one again. |
| Stop | Taking a piece or an action from customers at once, without waiting for a signature. |

## How customers are looked after

| Word | What it means |
|---|---|
| Gate | The code that checks every rule before an action. See [the gate](mechanisms/gate.md). |
| Case | A conversation that the chat passed to a person. See [Cases](screens/cases.md). |
| Human agent | A person of the company who answers customers. |
| Exception | The permission of a supervisor to do once what a policy refuses. |
| Second signature | The yes of another person, that some actions need when a human agent does them. |
| Visitor | Somebody who writes without having signed in. |

## How it is checked

| Word | What it means |
|---|---|
| Test | A question with what its reply must say, and must not say. |
| Critical question | A test that must never get worse, such as one about a scam. |
| Reserved question | A test that whoever writes the content cannot read. |
| Experiment | One run of many tests. |
| Report | Somebody says that a reply or a piece is wrong. |
