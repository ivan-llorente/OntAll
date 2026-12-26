---
title: The gate
summary: How code decides whether an action may run, whatever the model says.
also: [rules, policy, permission, blocked, denied, security, checks, guard, authorisation]
code: [knowledge/check.py, assistant/guard.py, knowledge/model.yaml]
tests: [tests/test_poc.py, tests/test_confirm.py]
kinds: [action]
tables: [gate_value]
---
## In short

Before any action runs, code checks up to eleven things in a fixed order. The first one that fails decides. The model asks for the action, but it never says whether it may be done.

## The problem it solves

A language model can be convinced. A customer may insist, lie or paste text that looks like an order. If the rules were only in its instructions, one good sentence could break them.

So the rules are not in the hands of the model. The model proposes an action, with its data. The gate reads the real data of the customer and answers.

## How it works

The checks go in this order:

| Check | The question it asks | If it fails |
|---|---|---|
| 1. Ownership | Does this belong to the customer? | It is refused |
| 2. Stopped | Has somebody stopped this action? | It is refused, and a person gets the customer |
| 3. Country | Is it offered in their country? | It is refused, and the chat offers a person |
| 4. Available | Is it turned on in their country? | It is refused, and the chat offers a person |
| 5. Assistant | Is it for customers, or only for human agents? | It is refused |
| 6. Conditions | Is the thing in the right state? | It is refused, and it says why |
| 7. Policies | Does it meet every rule of the company? | It is refused, with the message of the rule |
| 8. Data | Has the customer said everything that is needed? | The chat asks for what is missing |
| 9. Autonomy | May the chat do this by itself here? | A person does it |
| 10. Level | How delicate is it? | See below |
| 11. Second signature | Does it need another person? Only for human agents. | It waits for that signature |

Checks 2, 4 and 9 are only made where they make sense. For example, a test of the content does not look at what is stopped.

### The level of an action

Each action has a level. It says what has to happen before it runs:

| Level | Does the customer confirm? | Proof of identity | Who does it in the chat |
|---|---|---|---|
| Read | No | Signed in | The chat |
| Reversible | Yes | Signed in | The chat |
| Sensitive | Yes | Strong | The chat |
| Reserved | Yes | Strong | A person |
| Signed | Yes | Strong | The customer, in the app |

An action can say otherwise about the proof of identity, with `proof` in its card: always, never, or only on a condition, such as from an amount. It can be different in each country. The [flows](flows.md) use it in their steps.

### What it can answer

| Answer | What the customer sees |
|---|---|
| Allowed | It is done, and code checks that it really happened. |
| Denied | The reason, in the words that the company wrote. |
| Needs data | One question. |
| Needs verification | A request to prove who they are. |
| Needs confirmation | A card with what will change, and two buttons. |
| To the app | It is prepared, and they sign it in the app. |
| To a person | Their conversation goes to a human agent. |
| Needs a second signature | Nothing. It only happens to human agents. |

### It looks twice

While the customer thinks, things can change. So the gate asks again when they answer. It looks once more just before the action runs, with the data locked. If something has moved, nothing is done and the customer is told.

## An example

This example is of the invented bank. A customer in Spain writes: “I do not recognise this charge. Give me the money back”.

1. The model understands that they want to return a direct debit, and asks for that action.
2. The direct debit is theirs, nobody has stopped the action, and Spain offers it.
3. The condition holds: the direct debit has been charged.
4. The policy says that it can be returned within 56 days. The charge was 60 days ago, so the check fails.
5. The gate refuses it. The chat gives the message of the policy, which explains what else they can do.

If the charge had been 20 days ago, the policy would hold. The action is reversible, so the customer would get a card to confirm it.

It does not matter how the customer asks. The number of days comes from the system of the company, not from the conversation.

## What it does not do

- It does not check what the chat **says**. A wrong sentence is prevented by signing the content and by the tests.
- It does not know whether a rule is a good rule. It applies what was signed.
- It does not act on a guess. If a datum is missing in the systems of the company, it refuses.
- An exception does not switch it off. It only lets a human agent pass one policy, once, within the limit that the policy says.

## Where you see it

- In [Cases](../screens/cases.md), each action says **Allowed**, **Blocked**, **Another team**, **Needs a datum** or **Stopped**.
- In Conversations, each decision shows every check, with the value that it looked at.
- In Policies, you change the rules and see what would have happened with them.
- In Autonomy, you say in which countries the chat does each action by itself.
- In the interactive tour of How it works, you can follow it with your own hands.

## For whoever maintains it

- `gate_steps` in `knowledge/check.py` is the only place with the order. `gate` of `knowledge/model.yaml` names the checks, and `levels` has the table of above.
- `check.py` never reads the database. Whoever calls it gives it the state, so the same code serves the chat, the tests, the cases and the replay of policies.
- `decide` in `assistant/guard.py` builds the case for the chat and adds what may be said. A datum that is not there becomes `denied`, with the rule `missing_data`.
- `Gate.before` is the Strands hook that stops each tool before it runs. It leaves a permit, and `carry_out` runs nothing without one.
- Something that is missing is never different: a condition with `!=` and a datum that nobody knows is refused as `missing_data`.
- A check that needs a datum that the customer has not given yet waits, and the rest go on.
- To add a check: put it in `gate_steps`, add its name to `gate` in `model.yaml`, and say it in words in `explain.py` and in the trace of Conversations.
- The values that were looked at are kept in `gate_value`, never with the identity of the customer.
