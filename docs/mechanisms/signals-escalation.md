---
title: Signals and passing to a person
summary: How it is known that a person has to come in, and who decides it.
also: [escalation, handover, urgent, distress, noticing, human in the loop]
code: [assistant/noticing.py, assistant/guard.py, assistant/requests.py]
tests: [tests/test_poc.py, tests/test_requests.py]
kinds: [escalation]
---
## In short

Before the assistant answers, another small call reads the message and says which signs it sees. It only points. Code counts them, looks at the rules of the company and decides if a person comes in. In something serious, the customer first reads an approved text, not one of the model.

## The problem it solves

If the same model that answers had to notice an emergency, it could forget it because it was busy with the question. And if it decided alone, nobody would know why it passed some and not others.

## How it works

| Part | Who does it |
|---|---|
| Say which signs the message has | The model, in a call apart |
| Count how many times each one has appeared | Code |
| Compare it with the rules | Code |
| Say what the customer reads first | Code, with a signed text |
| Tell the team what happened | Code, with a summary by the model |

An escalation rule can do two things:

- **Offer** a person. The assistant goes on, and the customer chooses.
- **Pass** the conversation. The assistant stops, and only does what the rule still lets it do.
### Counters
Code also counts what does not depend on a sign: requests in a row without a solution, and identity checks that failed.
### Signs that every company has
- Somebody writes for another person. From then on, nothing of the customer is shown.
- Somebody does not accept what they were told. The page offers a manager and a complaint.

## An example

Somebody writes “a man on the phone is asking me for the code”. The small call points out a scam that is happening now. The rule passes it, and code says at once not to give the code. The security team gets an urgent case. The assistant did not write anything.

## What it does not do

- It does not judge the mood of the customer. It only looks for the signs that the company described.
- It may miss one, or see one that is not there. That is why **Person** is always in view.

## Where you see it

- In the [chat](../screens/chat.md), as the card of the request.
- In [Conversations](../screens/conversations.md), with the rule that passed it.
- In the tests, as “When a person comes in”.

## For whoever maintains it

- `notice` in `assistant/noticing.py` is the call. It returns the signs, the language and a summary in English.
- `_escalate` in `assistant/chat.py` compares the counts with `offer_when` and `pass_when`.
- What is not urgent waits in `support_case` with `waiting` until the customer sends it.
- The signs of every company are in `signals` of `model.yaml`.
