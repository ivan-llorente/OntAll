---
title: Processes
summary: The steps of each flow as its cards say them, and the situations that nobody has written.
also: [workflow, diagram, steps, order, dead end, questions, knowledge of operations]
pages: [processes]
calls: [desk/flows_cards]
code: ["web/app/(staff)/processes/page.tsx", desk/flows.py, flows/asking.py]
tests: [tests/test_flows.py]
---
## In short

How each flow goes, drawn from the same cards that the gate reads. Nobody writes the order: it comes out of what each step needs. Below are the situations in which nobody could go on. Each one is a question for operations.

## Who can open it

Human agents, for the flows of their departments and in their countries.

## What you see

- <!-- processes.steps -->Each step, with a number that says how many have to come before. Those with the same number are other ways, or can be done at the same time.
- <!-- processes.actor -->Who does it: the model, the code or a person. The code does a step only if the rules let it. Above its limit, a person does it.
- <!-- processes.needs -->**It needs**, and its **Rules**. A rule with **Also in the Assistant** is the same card in both products.
- <!-- processes.proof -->**Proof of identity** and **Second signature**: always, never or when. If nothing is said about the signature, it needs none.
- <!-- processes.anyway -->**It is done even if the case cannot get to its end**: a step that protects somebody, such as blocking a card.
- <!-- processes.loose -->A warning if a payment, or a change in the data of a customer, waits for no other step and follows no rule. What nobody has written is skipped.
- <!-- processes.questions -->**Questions for operations**: what stops the case, at which step and with an example. “No card says how to go on” has one line for each thing that the case may know, because each one is another question.

## What you can do

| On the screen | What happens | Who may | Can it be undone? |
|---|---|---|---|
| A process, or a country <!-- processes.pick --> | Shows its steps as they are there. | Who attends that team | Nothing changes |

The cards are changed in their files. The rules that both products use are changed in [Policies](policies.md).

## States and messages

| What you read | What it means |
|---|---|
| “All the situations that the rules tell apart were tried” | The amounts, dates and states just at each limit and just beyond it. |
| “has no processes for you yet” | The company has no flows, or they are of other teams. |

## What happens next

Take the questions to whoever knows the work. Somebody writes each answer in the files, as a card or a condition. When the program starts again, the question is gone. An answer may open another question, so look again.

## Common questions

### Does it find everything that is missing?

No. It finds where a case would stop. A step that nobody has told is not missed by anybody, so somebody of operations has to read the steps too. For example, the bank blocks an account and no card speaks of the salary that arrives tomorrow. That is not among the questions.

## For whoever maintains it

- `card` in `desk/flows.py` puts the cards in words, and `_place` works out the number of each step.
- `dead_ends` in `flows/asking.py` looks at 6,000<!-- = flows.asking.MOST --> situations at most.
