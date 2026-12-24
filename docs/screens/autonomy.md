---
title: Autonomy
summary: What the chat does by itself in each country, the plan to let it do more, and how to go back at once.
also: [phases, shadow, rollout, percentage, person, off, limits, plan]
pages: [autonomy]
calls: [desk/autonomy_list, desk/autonomy_get, desk/autonomy_propose, desk/autonomy_sign, desk/autonomy_withdraw, desk/autonomy_move, desk/autonomy_back, desk/autonomy_reason]
permissions: [actions]
settings: [signatures.autonomy]
tables: [autonomy, autonomy_plan, plan_signature, shadow_proposal]
code: ["web/app/(staff)/autonomy/page.tsx", "web/app/(staff)/autonomy/[action]/page.tsx", "web/app/(staff)/autonomy/shared.ts", web/parts/stopping.tsx, desk/autonomy.py, assistant/autonomy.py]
tests: [tests/test_autonomy.py]
---
## In short

For each action and country, this page says how much the chat does by itself. It grows step by step, with a plan that another person signs and conditions that have to be met. Going back is immediate, and nobody has to sign it.

## Who can open it

Everybody with a permission in the company can read it. The owner of the actions writes the plans and moves the phases. Another person signs each plan. Whoever may stop an action can also take it back.

## What you see

### Every action in every country

<!-- autonomy.grid -->The table has an action in each row and a country in each column. Each cell has its state and a figure of how it goes. Press one to open it.

<!-- autonomy.states -->

| State | What the customer gets |
|---|---|
| Off | The chat does not do it in that country. It says so, and passes the customer to the team. |
| Person | The chat collects the data, and a person does it. |
| Shadow | The same as “Person”. What the chat would have done is noted apart, to compare it. The customer notices nothing. |
| 5 %, 25 % | That part of the customers has it as “Chat”, always the same ones. The rest have it as “Person”. |
| Chat, or App | The chat does it with its confirmation, or the customer signs it in the app. |

- <!-- autonomy.exceeded -->A notice in red says when an action has passed a limit of its plan.
- <!-- autonomy.plans -->Below are the plans that wait for a signature, and whose it is.

### One action in one country

- <!-- autonomy-one.now -->**Now:** its state, since when, by whom and why, with its figures since then.
- <!-- autonomy-one.next -->**The next phase:** each condition is “Met”, “Not met” or “To know”.
- <!-- autonomy-one.plan -->**The plan in force:** its phases, its limits and the reason, with who wrote and signed it.
- <!-- autonomy-one.history -->**History:** what changed, when and by whom.

## What you can do

| On the screen | What happens | Who may | Can it be undone? |
|---|---|---|---|
| **Stop an action**, **Stop now** <!-- autonomy.stop --> | Opens the panel to stop it in the countries that you choose. | Whoever may stop actions | Yes, it can be resumed |
| **Country** <!-- autonomy-one.country --> | Goes to the same action in another country. | Everybody | Nothing changes |
| “Write a plan” <!-- autonomy-one.write --> | Choose the phases, and how many cases and days each one needs. Write the most changes not applied, complaints and corrections that you accept, and the reason. | The owner of the actions | Yes, **Withdraw it** |
| “Ask for the signature of …” | Sends the plan. Customers get the same. | The owner of the actions | Yes, **Withdraw it** |
| **Approve** <!-- autonomy-one.sign --> | Signs the plan. Customers get the same until somebody moves it. | Another person with permission, never who wrote it | With another plan |
| **Reject**, **Reject it** | Whoever wrote it reads why. | The same | They can write another |
| “Move to 5 %” <!-- autonomy-one.move --> | Moves to the next phase. **Customers notice it at once.** It is only possible with every condition met. | The owner of the actions | Yes, go back |
| **Back to Person** <!-- autonomy-one.back --> | From the next message on, a person does it, also in open conversations. | The owner of the actions, or whoever may stop it | Yes, move it again |
| **Go back** | Takes it to another earlier phase, or off. To turn it off you need a reason. | The same | Yes. If the plan does not have that phase, it needs another plan |
| **Save the reason** <!-- autonomy-one.reason --> | Writes later why it went back, when it was urgent. | The same | No |

## States and messages

| What you read | What it means |
|---|---|
| “Not offered” | The action does not exist in that country. |
| “Stopped. It was in 25 %” | Somebody stopped it. When it is resumed, it goes back to that state. Press **I will look at it** to tell the others that you take care of it. |
| “It cannot move on yet” | A condition is not met. The page says which one. |
| “To know” | The datum is not known, for example because the customer finishes in the app. Think about it before you move. |
| “There is no approved plan that goes further.” | Write a plan. |
| “Nobody here is the owner of the actions” | Ask the access administrator for somebody. |
| Somebody changed it meanwhile | Press **See how it is now**. |

## What happens next

While an action is in a phase, the page counts what happens. With the cases and the days that the plan asks for, and no limit passed, the owner can move it. Nothing moves on by itself.

A new action begins as “Off” in every country, and so does one that reaches a new country.

## Common questions

### What is “Shadow” for?

To know whether the chat would do the same as a person, without any risk. The plan needs at least 30<!-- = desk.autonomy.COMPARED --> comparisons.

### Is it the same as stopping an action?

No. Stopping is for when something is wrong, and says to customers that it is not available. Going back is part of the normal way: a person does it instead.

### Who is in the 5 %?

Always the same customers. The program chooses them from their identity, so nobody goes from one side to the other in the middle of something.

## For whoever maintains it

- `assistant/autonomy.py` tells the gate the state for each customer. The gate has two checks for it, `available` and `autonomy`.
- `desk/autonomy.py` counts the figures. Tests, and what the human agents do with their assistant, do not count.
- The level of risk of the action sets how far it can go. This page cannot go past it.
- Moving looks at every condition again at that moment, because the page may be some minutes old.
