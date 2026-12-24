---
title: What the system cannot prevent
summary: What can still go wrong, what has not been tested and what is not built.
also: [risks, known issues, not built, disclaimer, production, security, caveats]
code: [assistant/guard.py, assistant/hiding.py]
tests: [tests/test_poc.py]
---
## In short

Code makes sure of what is done: the rules, whose data they are and what was really changed. It does not make sure of every sentence that the model writes. This page says what can still go wrong, what nobody has tested yet and what is missing for real customers.

## The problem it solves

A product like this seems to do everything well in a demonstration. Whoever decides to use it has to know where its limits are before a customer finds them.

## How it works

### What can go wrong
| What | What helps | What is left |
|---|---|---|
| The model says something that the text does not say | Signed texts, sources and tests | It can still happen. Read real replies |
| It opens the wrong topic | Tests and What to fix | The customer does not get an answer that exists |
| It does not see an emergency | A call apart, and the button **Person** | Some may be missed |
| It writes something that looks like a promise | Code does not show it if the action was not done | Outside an action, it is only text |
| A personal datum is not hidden | People can hide more | It is a net, not a guarantee |
| Somebody signs without looking | It is seen if they are too quick | Nobody can force them to read |
### What has not been tested
- The product has been tested without a model, with replies prepared beforehand. With a real one, only a few runs have been made.
- The texts in nine languages were written by an AI. Native speakers have not reviewed them.
- Nobody has measured it against another way of doing it.
### What is not built
- A real sign-in, for customers and for the staff.
- The connection with the systems of a company. They are simulated.
- Encryption, copies that are made by themselves and notices by email.
- A limit of how much each customer can use it.

## An example

A customer asks how long a refund takes. The article says “up to 10 days”, and the model writes “in 10 days”. No rule fails, because it is not an action. A test with that question, or a customer who presses **Not right**, is what would show it.

## What it does not do

- This list is not complete. If you find another limit, add it with the change that shows it.

## Where you see it

- In [Experiments](../screens/experiments.md) and [What to fix](../screens/quality.md), you see how much each thing happens.

## For whoever maintains it

- Before real customers use it: a sign-in, HTTPS, encrypted data, copies, limits of use and an agreement with the provider of the model about the data.
- The server only answers to the same computer. It is not a server for the internet.
- The provider of the model gets the message, the open pieces and the data of the customer that are needed.
