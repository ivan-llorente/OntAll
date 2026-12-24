---
title: The trace of a conversation
summary: What is written of each conversation, to be able to rebuild it, and for how long.
also: [audit log, observability, retention, evidence, events, gdpr]
code: [assistant/tracing.py, desk/conversations.py]
tests: [tests/test_tracing.py]
tables: [event, event_text, promise_check, reveal, should_hide, record]
jobs: [tracing]
---
## In short

Each step of a conversation is written: what was said, which topics opened, which version of each piece was used, and what each check of the gate looked at. It can be rebuilt months later. The values of the customer are apart and are deleted after some days. What was decided stays.

## The problem it solves

When a customer says “you told me yes”, somebody has to be able to know what they were told, and with which rule. But keeping everything for ever is a danger too.

## How it works

| What is written | For how long |
|---|---|
| What was decided, by which rule and how it ended | It is not deleted |
| Which version of each piece was used | It is not deleted |
| The values that the gate looked at | 90<!-- = settings.trace.days --> days, unless the settings say another figure |
| The figures inside the messages | The same |
| Who saw a hidden datum, and why | It is not deleted |
### Who wrote each sentence
The trace says if it was the model, a signed text or a person.
### Promises that nobody received
If the chat said “I have passed it to the team” and there is no case after 5<!-- = assistant.tracing.PROMISED --> minutes, it is written as an unfulfilled promise. What to fix shows it.

## An example

A customer complains three months later about a refusal. The trace says which rule refused it, in which version, and that the check that failed was that of the days. The number of days was already deleted.

## What it does not do

- It does not keep what the model thinks, only what it does.
- It does not hide by itself every name. See [Hiding personal data](hiding.md).
- A complaint is not deleted with the conversation.

## Where you see it

- In [Conversations](../screens/conversations.md).
- In [Rebuild what happened to a customer](../processes/rebuild-a-conversation.md).

## For whoever maintains it

- `save` in `assistant/tracing.py` is the only door: everything that happens goes through it.
- `event` has what happened, and `gate_value` the values. That is why they can be deleted apart.
- The thread `tracing` looks every 60<!-- = assistant.tracing.EVERY --> seconds at the promises and at what has to be deleted.
- The pages of the staff use the number of the conversation, never its id.
