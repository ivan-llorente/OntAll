---
title: Stops
summary: How something published stops being used in the next message, without publishing anything.
also: [kill switch, emergency, withdraw, incident, block]
code: [assistant/stops.py, desk/stopping.py]
tests: [tests/test_stopping.py]
tables: [stop, stop_request, stop_told]
---
## In short

A stop is a note apart from the release, and the chat reads it in every message. The model does not get the text of what is stopped, not even if it had read it before in that conversation. One person can stop. To resume, another one has to sign.

## The problem it solves

Publishing a correction takes a draft, a test and a signature. If something is doing harm, that is too slow. And an open conversation would go on with the old text.

## How it works

| What is stopped | What changes |
|---|---|
| An article | Its text is replaced by a notice. The chat says that it cannot confirm it now and offers a person |
| A topic | The same with all its articles |
| A rule, product or reason | Its text is not used to explain anything |
| An action | The gate refuses it, and a person gets the customer |
### In the conversations that are open
Before the model gets what it had read, code takes out the answer that is stopped and the replies that rested on it. When it comes back as it was, the assistant is told to open the topic again. If it comes back with another version, an open conversation still has [the release with which it began](releases.md), with the text that was wrong. So it stays stopped there, and only new conversations read the new version.
### What the customer hears
There are three possible texts: the general one, another one written for that stop, or none if the model can answer with the rest.
### An action halfway
Nothing that waits for a confirmation runs. What was already sent is still [checked](running-actions.md).

## An example

At 11:00 an article says that a card is free, and it is not. At 11:01 somebody stops it. A customer who had read it writes “then I want it”. The assistant does not have that text any more, and says that it cannot confirm it now.

## What it does not do

- It does not correct what a customer has already read.
- It does not come back by itself when the chosen time passes. Whoever stopped it is told.
- Nobody gets an email. The notice is in the console.

## Where you see it

- In [Content](../screens/content.md), [Versions](../screens/versions.md) and [Autonomy](../screens/autonomy.md).
- In [Stop something at once](../processes/emergency-stop.md), step by step.

## For whoever maintains it

- `Stopped` in `assistant/stops.py` is a release without what is stopped. The release itself does not change.
- `scrub` cleans what the conversation had read.
- The check `stopped` of the gate reads `state["stop"]`. Whoever builds a state by hand has to put it in.
- The pieces that expire use the same mechanism: see [Review dates](expiry.md).
