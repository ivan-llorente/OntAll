---
title: The second signature
summary: Why some actions of the staff need two people, and what is checked when the second one signs.
also: [four eyes, dual control, segregation of duties, approve]
code: [assistant/signatures.py, desk/second.py]
tests: [tests/test_second.py]
---
## In short

An action can ask that a second person signs it before a human agent does it. Whoever signs took no part in the case, and says what proves it before reading the opinion of the first. When they sign, everything is checked again, and if any datum has changed it does not count.

## The problem it solves

One person alone can make a mistake, or be deceived by somebody who presses them. A second signature only helps if whoever gives it looks. If they only press a button, it is worse than none, because everybody trusts it.

## How it works

| What is done | Why |
|---|---|
| Whoever took part in the case cannot sign | They have already made up their mind |
| First they say what proves it | So that they look at the facts |
| Then they see the opinion of whoever asks | So that it does not decide for them |
| It lasts 30<!-- = assistant.signatures.MINUTES --> minutes, or what the action says | The facts get old |
| A mark is kept of all the data of the customer | If something changes, it was signed about something else |
| The gate checks everything when it is signed | The signature adds, it never replaces |

The action says if it always needs it, or only from some amount or in some countries.

## An example

A human agent asks to close a fraud alert. While the second person reads, the customer gets another strange charge. The data are not those of before, so the request ends and it has to be asked for again.

## What it does not do

- It does not replace the confirmation of the customer.
- It is not the signature of the content. That one is about [what customers read](risk-signatures.md).
- The customer's chat cannot ask for it. If it is needed, a person does it.

## Where you see it

- In [Second signatures](../screens/signatures.md), where it is given.
- In [Cases](../screens/cases.md), where it is asked for.

## For whoever maintains it

- It is the last check of the gate, `second_signature`, only for human agents.
- `marks` in `assistant/signatures.py` makes the mark of each datum, and `moved` says what changed.
- `desk/second.py` finds what is in favour and against, without a model.
