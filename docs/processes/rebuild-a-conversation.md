---
title: Rebuild what happened to a customer
summary: How to find a conversation and know what was said, what was decided and with which rule.
also: [trace, audit, investigate, evidence, export, what happened]
code: [desk/conversations.py, desk/masking.py, assistant/tracing.py, "web/app/(staff)/conversations/page.tsx", "web/app/(staff)/conversations/[number]/page.tsx", "web/app/(staff)/conversations/result.tsx", web/parts/exporter.tsx]
tests: [tests/test_tracing.py]
---
## In short

Find the conversation by its case, its piece or its day. You read what was said and, step by step, what happened inside: which topic opened, which rule decided and with which values. Personal data are hidden. To see one you need a reason and a case, and it is noted who saw it.

## When it begins

A complaint, a control, a case that you do not understand or an example of What to fix.

## The way

| Step | Who | Where | Do customers notice? |
|---|---|---|---|
| 1. Find it | Quality, Risk, independent control or an owner | Conversations | No |
| 2. Read what happened | The same person | The page of the conversation | No |
| 3. See a hidden datum, if it is needed | Quality, Risk or independent control | The same page | No |
| 4. Say what has to change | It depends on what it is | The same page | No |

A human agent opens the conversations of their own cases from the case.

## Step by step

### 1. Find it
[Conversations](../screens/conversations.md) searches by number of the case, piece, action, rule, result, country, language and dates. It does not search by the name of a customer.
### 2. Read what happened
Go to the message that matters, and open what happened inside. It says:

- Which topics the assistant looked at and which pieces it was given, with their version.
- What it asked for, and each check of [the gate](../mechanisms/gate.md). The first “No” is the one that decided.
- Which data of the customer were read at that moment.
- How it ended, and whether it was checked in the system of the company.
### 3. See a hidden datum
Press **See a hidden datum** and write the reason and the number of the case. You see only that one, for a time. Your name stays in the list that independent control reads.
### 4. Say what has to change
| You are | What you do |
|---|---|
| Somebody who may change the piece | **Create a proposal from here** |
| Independent control | **Note a finding**. The department answers it |
| Anybody who opens it | **Write a note** |

## Where it can turn off

| What happens | What to do |
|---|---|
| The values are not there. | Their time passed and they were deleted. What was decided and why is still there. |
| “Not recorded” | It is from before that was kept. |
| A name is in view. | **Hide it**, in “This should be hidden”. |
| You cannot open it. | It is of another department or country. |

## How it ends

You know which piece, rule or person decided. If something has to be corrected, it is already on its way to whoever can do it.

Independent control can also export it, with a fingerprint that shows that nobody has changed the file.

## Time limits

| What | How long |
|---|---|
| Values and figures of each decision | 90<!-- = settings.trace.days --> days, unless the settings say another figure |
| A hidden datum in view | 30 minutes |

## For whoever maintains it

- `assistant/tracing.py` writes what happens, and deletes the values when their time passes.
- `desk/masking.py` hides the data on the server, before it sends anything. It is a net and not a guarantee.
- Nothing changes a trace. Notes, findings and views are kept beside it.
