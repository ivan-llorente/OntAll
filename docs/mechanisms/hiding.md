---
title: Hiding personal data
summary: Where personal data are hidden, and what can still get through.
also: [masking, pii, privacy, redaction, gdpr, card numbers]
code: [assistant/hiding.py, desk/hiding.py, desk/masking.py]
tests: [tests/test_visitors.py, tests/test_sources.py, tests/test_tracing.py]
---
## In short

Personal data are hidden in three places: in what customers write, in the documents that are loaded and in the conversations that the staff read. In the first two, before anything is saved. It is a net and not a guarantee, so in each place a person can hide more.

## The problem it solves

A customer writes the number of their card without being asked. A ticket has the name of somebody. If they are saved, they stay in the database, in the copies and in what the model reads.

## How it works

| Where | What is hidden | When |
|---|---|---|
| What a customer writes | Numbers of cards and codes | Before it is saved or sent to the model |
| A document | Names, emails, telephones, accounts and documents of identity | Before it is saved. Whoever loads it sees it and can hide more |
| A conversation, for the staff | All that the company knows of that customer, and what looks like a datum | On the server, before it reaches the page |

In a document or a conversation, the same person always has the same mark. So the conversation can still be followed.
### Seeing a hidden datum
Some people can see one, with a reason and the number of a case, during 30 minutes. It is noted for good.

Whoever has the case sees it all, because they need it to attend the customer.

## An example

A customer writes “my card is” and its sixteen digits. The number is right, so code sees that it is a card. It is replaced before the message is kept, and the chat tells the customer. The model never had it.

## What it does not do

- A number written in words, or in two messages, goes through.
- A name that nobody knows is not found.
- What the assistant needs from the customer is sent to the provider of the model, such as their data to answer them.

## Where you see it

- In the [chat](../screens/chat.md), as a notice.
- In [Sources](../screens/sources.md), when a document is loaded.
- In [Conversations](../screens/conversations.md), with **See a hidden datum**.

## For whoever maintains it

- `assistant/hiding.py` is for what is written, `desk/hiding.py` for documents and `desk/masking.py` for conversations.
- The number of a card has to pass its check digit. If not, it is taken as another number.
- `mark` depends on the conversation, so the same person cannot be followed from one to another.
