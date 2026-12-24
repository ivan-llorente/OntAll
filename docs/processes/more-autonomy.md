---
title: Give more autonomy to an action
summary: How the chat begins to do an action by itself, a few customers at a time.
also: [phases, rollout, shadow, automatic, plan, percentage]
code: [desk/autonomy.py, assistant/autonomy.py, "web/app/(staff)/autonomy/page.tsx", "web/app/(staff)/autonomy/[action]/page.tsx", "web/app/(staff)/autonomy/shared.ts", web/parts/stopping.tsx]
tests: [tests/test_autonomy.py]
settings: [signatures.autonomy]
---
## In short

A new action begins off in every country. You write a plan that says by which phases it grows, what each one needs and what limits it. Another person signs the plan. Then you move it by hand, phase by phase, when the conditions are met. Going back takes effect at once.

## When it begins

An action is published, or begins to exist in another country. Or it has been in one phase for some time and it goes well.

## The way

| Step | Who | Where | Do customers notice? |
|---|---|---|---|
| 1. Write the plan | The owner of the actions | Autonomy, the action in its country | No |
| 2. Sign it | Another person | The same page | No |
| 3. Move it to its first phase | The owner of the actions | The same page | **Yes, at once** |
| 4. Watch it and move it again | The owner of the actions | The same page | **Yes, at once** |

## Step by step

### 1. Write the plan
In [Autonomy](../screens/autonomy.md), choose the action and the country. The phases are these:

| Phase | Who does it | What it is for |
|---|---|---|
| Off | Nobody | The chat does not offer it. |
| Person | A person. The chat collects the data | To begin. |
| Shadow | A person. What the chat would have done is noted apart | To compare both, 30<!-- = desk.autonomy.COMPARED --> times at least. |
| 5 % and 25 % | The chat, for that part of the customers. A person, for the rest | To see it work with few. |
| Chat | The chat, for everybody | The end. |

For each phase, say how many cases and days it needs. Say also how many failures, complaints and corrections you accept.
### 2. Somebody else signs the plan
Nothing changes for customers. The plan only says what may be done later.
### 3 and 4. Move it
When all the conditions of a phase are met, the button “Move to…” is ready. Press it. Customers notice it from their next message, also in open conversations.

The same customers are always in the 5 %, so nobody gets one thing today and another tomorrow.

## Where it can turn off

| What happens | What to do |
|---|---|
| “It cannot move on yet” | Read which condition is missing. Time or cases are needed. |
| A limit is passed. | The page says so and does not let you move on. **Nothing goes back by itself**: decide whether to press **Back to Person**. |
| Something serious happens. | [Stop the action](emergency-stop.md). When it is resumed, it goes back to its phase. |
| The customer signs in the app. | The page cannot know everything about how it ended. It says so, and you decide. |
| Some actions do not reach Chat. | Their level says that a person does them, or the customer in the app. No plan can go further. |

## How it ends

The action is in the last phase of its plan. To go further another plan is needed. Every move stays written, with who did it and the figures of that moment.

## Time limits

| What | How long |
|---|---|
| Cases and days in each phase | Those of the plan |
| To sign the plan | No limit. Until then it cannot move |

## For whoever maintains it

- What the chat does is not in the release. It is read again before each action, like a stop.
- `assistant/autonomy.py` chooses the part of the customers from their id, so it is always the same.
- `COMPARED` in `desk/autonomy.py` is 30<!-- = desk.autonomy.COMPARED -->: the comparisons that shadow needs at least, whatever the plan says.
- The level of the action, in `model.yaml`, says the most that the chat may do. Autonomy can only take away from it.
