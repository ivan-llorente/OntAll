---
title: Exceptions
summary: How one rule can be passed once, without opening a hole for the rest.
also: [override, authorisation, supervisor, one time]
code: [assistant/exceptions.py, desk/excepting.py]
tests: [tests/test_shift.py]
tables: [exception_request]
---
## In short

Some policies let a supervisor authorise a case that they refuse. The authorisation is for one action, one thing and some values, and is spent when it is used. It lasts one hour. The gate still checks all the rest. The customer's chat can never use one.

## The problem it solves

Real life has cases that no rule foresaw. If the only way is to go round the system, nobody will know what was done. Here it is asked for, somebody else decides, and it is written.

## How it works

1. The policy says that it admits exceptions, and up to which limit.
2. The human agent asks for one, with the values and the reason.
3. The gate says if with the exception it could be done. If another rule also says no, it is not even asked for.
4. A supervisor who did not ask for it decides.
5. When the action runs, the exception is spent.

## An example

A human agent may give up to 20 €, and the rule lets a supervisor authorise up to 100 €. They ask for 60 €. The supervisor authorises it. If the human agent then tries with 80 €, it does not count: it was for 60 €. The figures are invented.

## What it does not do

- It does not change the rule for the next customer.
- It does not pass over the identity, the confirmation or the second signature.
- It does not go above the limit that the policy says.

## Where you see it

- In [Cases](../screens/cases.md), where it is asked for.
- In [Shift](../screens/shift.md), where it is decided.
- In [Conversations](../screens/conversations.md), as “No, but it was authorised”.

## For whoever maintains it

- `exception` of a policy has `by`, who may, and `up_to`, the limit. Without it there are none.
- `locked` in `assistant/exceptions.py` takes it inside the transaction, so it cannot be used twice.
- If the system was never asked for the change, `give_back` returns it.
