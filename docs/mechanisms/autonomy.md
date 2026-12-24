---
title: Autonomy
summary: How much of an action the chat does without a person, country by country.
also: [rollout, percentage, shadow mode, phases, canary, automation]
code: [assistant/autonomy.py, desk/autonomy.py]
tests: [tests/test_autonomy.py]
tables: [autonomy, shadow_proposal]
---
## In short

Each action has a phase in each country. It begins off, passes through people and through shadow, and reaches the chat a few customers at a time. A person moves it, with figures and a signed plan. Nothing moves forward by itself, and going back is immediate.

## The problem it solves

Nobody knows how well the chat does something until it does it. Turning it on for everybody at once is a bet. Here it is tried with little, it is looked at, and then it goes on.

## How it works

| Phase | Who does it | What is learned |
|---|---|---|
| Off | Nobody | |
| Person | A person, with the data already collected | How many ask for it |
| Shadow | A person | Whether the chat would have done the same |
| 5 % and 25 % | The chat, for that part | What fails, with few customers |
| Chat | The chat, for everybody | |
### Which customers are in the 5 %
A number is worked out from the customer, always the same. Whoever is in the 5 % is also in the 25 %. So nobody gets one thing today and another tomorrow.
### How shadow compares
When the chat would have done something, it notes it and tells nobody. When the person closes the case, code compares both. If the difference is only in words written by somebody, it says that it cannot be compared.
### The most that is possible
The level of the action wins. If it says that a person does it, no phase changes that.

## An example

In Spain an action is at 25 %. There are more complaints than the plan accepts. The page says so and does not let it go on. The owner of the actions presses **Back to Person**, and from the next message on people do it.

## What it does not do

- It does not go back by itself, also if a limit is passed. It tells you, and a person decides.
- It does not affect human agents. They can always do what the rules allow.

## Where you see it

- In [Autonomy](../screens/autonomy.md), with the grid of actions and countries.
- In [Give more autonomy to an action](../processes/more-autonomy.md), step by step.

## For whoever maintains it

- The checks `available` and `autonomy` of the gate read the table `autonomy` each time. It is not in the release.
- `place` in `assistant/autonomy.py` gives each customer a number from 0 to just under 100.
- `shadow_proposal` has what the chat would have asked for, until it is compared.
