---
title: An exception to a rule
summary: How a supervisor lets a human agent pass one rule, once.
also: [authorise, override, supervisor, goodwill, limit, permission for one case]
code: [desk/excepting.py, assistant/exceptions.py, desk/shift.py]
tests: [tests/test_shift.py]
---
## In short

A rule refuses something, and the human agent thinks that in this case it should be done. They ask a supervisor, with the reason. If it is authorised, they can do exactly that, once and during one hour. All the other rules still count. The customer never asks for it, and the chat cannot.

## When it begins

In [Cases](../screens/cases.md), an action says **Blocked**, and its rule admits exceptions. Most of them do not: whoever writes the rule says so in it.

## The way

| Step | Who | Where | Do customers notice? |
|---|---|---|---|
| 1. Ask for it | The human agent who has the case | The case | No |
| 2. Decide | A supervisor who did not ask for it | Shift | No |
| 3. Do it | The human agent | The case | **Yes** |

## Step by step

### 1. Ask for it
Press **Ask for authorisation**. Say what for, how much and why. If the amount is more than the rule lets anybody authorise, the page says so.
### 2. The supervisor decides
In [Shift](../screens/shift.md) they see the reason, which rule says no, what code has checked and what will change.

| Button | What happens |
|---|---|
| **Authorise** | The human agent may do it, once and during one hour |
| **Refuse** | The rule stands, and they read why |
| **Ask for another amount** | The supervisor proposes a figure, and the human agent asks again |
### 3. Do it
The human agent presses **Prepare it**. The gate checks everything else again. If the action needs it, the customer confirms.

## Where it can turn off

| What happens | What to do |
|---|---|
| The hour passes. | Ask again. |
| The data of the customer changed. | The gate looks at the new ones. If another rule fails, it is not done. |
| The rule admits no exceptions. | It cannot be done. If the rule is wrong, [report it](report-a-fault.md). |
| You are a supervisor and you have the case. | Somebody else decides. |
| Somebody authorises everything in a few seconds. | Shift and Quality see it, to read those decisions again. |

## How it ends

The action is done, and the conversation says “No, but it was authorised”, with who did it. The next time, the rule counts again.

## Time limits

| What | How long |
|---|---|
| To decide | No limit, but the case has its own |
| To use it | 1<!-- = assistant.exceptions.LASTS --> hour, once |

## For whoever maintains it

- The field `exception` of a policy says up to which limit it can be passed. Without it, there are no exceptions.
- An authorisation is for one action, one thing and some values. `assistant/exceptions.py` spends it when the action runs.
- An exception does not touch the second signature. If the action needs one, it is asked for too.
