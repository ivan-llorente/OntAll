---
title: Change a setting
summary: How to change a rule of the console, such as how many people sign.
also: [configuration, options, parameter, signatures needed, how many sign]
code: [desk/settings.py, assistant/settings.py, "web/app/(staff)/settings/page.tsx"]
tests: [tests/test_settings.py, tests/test_settings_page.py]
---
## In short

Somebody of Risk chooses the new value and reads what it would do. Another person of Risk signs it, and it counts at once. The history keeps both names and the reason. If the company wants to go back, it is another change, in the same way.

## When it begins

The company wants to work in another way. For example, two signatures for high risk, more time to review or fewer days of data.

## The way

| Step | Who | Where | Do customers notice? |
|---|---|---|---|
| 1. Choose the value | Risk and compliance | Settings | No |
| 2. Ask for the signature | The same person | Settings | No |
| 3. Sign | Another person of Risk | Settings, or their inbox | Nearly never |

## Step by step

### 1. Choose the value
In [Settings](../screens/settings.md), press the value that you want. “Your changes” says what it would do, and what stops it. You can change several at once.
### 2. Ask for the signature
Write the reason and press “Ask for the signature of …”. Until somebody signs, everything goes on as before.
### 3. Somebody else signs
They read the same as you, and press **Approve** or **Reject**. If nobody else is of Risk, an owner can sign.

## Where it can turn off

| What happens | What to do |
|---|---|
| There are not enough people for that number of signatures. | [Give access](give-access.md) to somebody first. |
| Somebody has already asked to change it. | That request has to be decided first. |
| You want to keep data for fewer days. | It **deletes** what is older, and it cannot be recovered. The page asks twice. |
| What you want is not in the list. | It is not a setting. Some things never change: nobody signs what they wrote, and one person can stop. |

## How it ends

The value counts for what is asked for from then on. What was already waiting for a signature keeps the rule with which it was asked.

## Time limits

| What | How long |
|---|---|
| To sign it | No limit |
| To take effect | At once |

## For whoever maintains it

- `assistant/settings.py` has each setting, its values and the one with which it begins. `knowledge/settings.yaml` can change that one for each company.
- The code asks with `setting()` each time, so nothing has to be started again.
- To add another one, see the guide to add a setting.
