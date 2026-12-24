---
title: Policies
summary: How a rule of the company is written so that people read it and code checks it.
also: [rules, compliance, conditions, business rules, limits, refuse]
code: [desk/rules.py, knowledge/check.py]
tests: [tests/test_policies.py]
kinds: [policy]
---
## In short

A policy says the same thing in three ways: for people, for code and for the customer. Code checks it with the real data before an action runs. The page warns if the three do not agree. A rule changes without touching the program.

## The problem it solves

If a rule is only in a document, each person applies it in their own way, and the model too. If it is only in the program, nobody in the company can read it or change it.

## How it works

| Part | Who reads it | Example |
|---|---|---|
| What it says | The staff | A direct debit can be returned within 56 days |
| What is checked | Code | Days since the charge, at most, 56 |
| What the customer hears | The customer, in their language | Why not, and what else there is |
| Who it passes to | Code | The team that takes it, if there is one |

A condition compares a datum with a value or with another datum. The data can be of the thing, of the customer, of the conversation or of the human agent.
### If a datum is missing
It is a no. A rule that cannot be checked is not held.
### If several rules fail
The first one decides, in the order in which the action names them.
### Wider or stricter
Code works out whether a change allows more or less than before. It is used to show [what would have happened](../processes/change-a-rule.md) and to stop a country from relaxing a common rule.

## An example

The rule says that a human agent can give up to their own limit. The check compares the amount with the limit of that person. The same rule serves everybody, without a figure for each one.

## What it does not do

- It does not understand the text of the rule. If the text says 30 and the check says 56, the page warns, and a person corrects it.
- A policy says when an action may be done. It does not say who may see an answer.

## Where you see it

- In [Policies](../screens/policies.md), you read and change them.
- In [Conversations](../screens/conversations.md), you see which one decided.

## For whoever maintains it

- The fields are `rule`, `checks`, `if_fails` and `hands_over_to`. The operators are in `model.yaml`.
- `desk/rules.py` says a condition in words, and compares the three parts by their figures.
- `if_fails` is a base for the model, which says it in the language of the customer. It cannot change the decision.
