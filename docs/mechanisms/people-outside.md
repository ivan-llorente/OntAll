---
title: Visitors and representatives
summary: What somebody gets who has not signed in, or who writes for another person.
also: [anonymous, guest, on behalf, third party, not signed in, authorisation]
code: [assistant/chat.py, assistant/front.py, assistant/hiding.py]
tests: [tests/test_visitors.py]
tables: [urgent_warning]
---
## In short

Whoever has not proved who they are gets only public information. The assistant has no way of reading data or doing anything for them. It is not a rule that it has to remember: those tools do not exist in their conversation. If a customer says that they write for somebody else, the same happens from then on.

## The problem it solves

Many frauds begin with “I am calling for my mother”. If the assistant had the data in front of it, a good story could get them out.

## How it works

| | Customer | Visitor | Representative |
|---|---|---|---|
| Public answers | Yes | Yes | Yes |
| Answers only for customers | Yes | No | No |
| Their data | Yes | No | No |
| Actions | Yes, through the gate | No | No |
| A person | Yes | Yes | Yes, who checks the authorisation |
| Warn of a theft | Yes | Yes, with a name and a telephone | Yes |
### When a customer writes for somebody else
The sign appears in the message, and code changes the conversation before the assistant reads anything. What was already on its way does not run. A person checks the authorisation.
### The country
A visitor has no contract, so the country is asked if it changes the answer. See [Countries](countries.md).
### Too many warnings
More than 5<!-- = assistant.systems.WARNINGS --> warnings of theft from the same browser in an hour are not sent. The page gives a telephone.

## An example

A customer has signed in and writes “now I want to see the account of my father”. From that message on, the chat explains how an authorisation is given and offers a person. It does not show anything of either.

## What it does not do

- It does not check authorisations. A person does it.
- It does not know who is behind a session that was left open. For sensitive actions the identity is asked for again.

## Where you see it

- In the [chat](../screens/chat.md), when you choose who you are.
- In [A theft reported by somebody not signed in](../processes/theft.md).

## For whoever maintains it

- `visitor` is one of the readers of `model.yaml`. The pieces marked `only_customers` are not in its rows.
- `build` in `assistant/agents.py` gives the tools of data and actions only to a customer.
- `_for_another` in `assistant/chat.py` makes the change in the middle of a conversation.
