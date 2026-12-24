---
title: Conversations
summary: What was said to a customer and why, step by step, with personal data hidden.
also: [trace, audit, log, history, privacy, hidden data, export, evidence, why]
pages: [conversations]
calls: [desk/trace_list, desk/trace_get, desk/trace_reveal, desk/trace_hide, desk/trace_remark, desk/trace_draft, desk/trace_export, desk/trace_accesses]
settings: [trace.days, trace.keep_values]
tables: [conversation, event, event_text, reveal, should_hide, remark]
code: ["web/app/(staff)/conversations/page.tsx", "web/app/(staff)/conversations/[number]/page.tsx", "web/app/(staff)/conversations/result.tsx", web/parts/exporter.tsx, desk/conversations.py, desk/masking.py, assistant/tracing.py]
tests: [tests/test_tracing.py]
---
## In short

This page rebuilds a conversation: what was said on one side, and what happened inside on the other. You see what the assistant read, what it proposed, each check of the gate and the result. Personal data is hidden, and seeing it leaves a trace.

## Who can open it

- **Quality, Risk and independent control** read the conversations of their countries, with personal data hidden.
- **Customer care** opens only the conversations of the cases that they handle. For them nothing is hidden, because they need to know who they talk to.

Only independent control sees who has looked at hidden data, and exports files.

## What you see

### The list

<!-- conversations.list -->Each conversation has its result, its action, its country and its language. Some have a mark:

- “Promised, and nobody has it”: the customer read that a person would come, and no case arrived.
- “Human agent”: a member of the team talked to their assistant.
- “Test”: somebody of the staff was trying the chat.

<!-- conversations.no-names -->A conversation is found by the number of its case, never by the name of the customer.

### One conversation

- <!-- conversation.said -->**What was said:** each message, and who wrote it: the model, an approved text, the page, a person or a button.
- <!-- conversation.inside -->**What happened inside:** the pieces that were read, with their version, what the assistant proposed, each check of [the gate](../mechanisms/gate.md) with its answer, and the result.
- <!-- conversation.hidden -->**What is hidden:** names, accounts, telephones and other personal data have a mark in their place. The server hides them before it sends the page.
- <!-- conversation.similar -->**Similar cases:** other conversations with the same action in the same country.
- <!-- conversation.kept -->**How long it is kept:** the values and the figures are deleted 90<!-- = settings.trace.days --> days after the last message, unless Settings says another number. What was decided stays.

## What you can do

### Find one

| On the screen | What happens | Who may | Can it be undone? |
|---|---|---|---|
| The filters <!-- conversations.filters --> | Search by case, piece, action, rule that decided, result, whether it passed to a person, country, language and dates. | Whoever opens the page | Yes, **Remove the filters** |
| **Earlier ones**, **Later ones** <!-- conversations.pages --> | Go to the next page of the list, or back to the one before. The most recent conversations come first. | Whoever opens the page | Yes |
| **Show tests** <!-- conversations.tests --> | Adds the conversations that the staff made to try the chat. | Whoever opens the page | Yes, untick it |
| **See the last ones** | Goes back to the first page. | Whoever opens the page | Nothing changes |

### In a conversation

| On the screen | What happens | Who may | Can it be undone? |
|---|---|---|---|
| **Create a proposal from here**, **Open the draft** <!-- conversation.proposal --> | Opens a draft with one of the pieces that were used. The draft remembers this conversation. | Whoever may change that piece | Yes, discard the draft |
| **See a hidden datum** <!-- conversation.reveal --> | Shows that datum for 30 minutes. You need a reason and the number of a case. It stays in your name. | Quality, Risk and independent control | No, it is noted for good |
| **This should be hidden**, **Hide it** <!-- conversation.hide --> | Hides a name or a number that was left in view in this conversation. | The same | No |
| **Write a note**, **Save the note** <!-- conversation.note --> | Goes beside the conversation, with your name. | Whoever opens the conversation | No |
| **Note a finding**, **Send the finding** <!-- conversation.finding --> | Goes to the inbox of whoever is in charge of the department. It changes nothing by itself. | Independent control | No |
| **Export the conversation** <!-- conversation.export --> | Saves a file, still with the data hidden, and shows its fingerprint. The export is noted. | Independent control | No |

### For independent control

| On the screen | What happens | Who may | Can it be undone? |
|---|---|---|---|
| “Who has seen a hidden datum” <!-- conversations.control --> | Lists who, when, in which conversation and with which reason. | Independent control | Nothing changes |
| **Export their permissions** <!-- conversations.permissions --> | Saves the permissions of a person in a file, with its fingerprint. | Independent control | No, the export is noted |

The customer notices none of this.

## States and messages

| Result | What it means |
|---|---|
| Answered | The assistant answered, and no action was asked for. |
| Done | The action was done. |
| Refused | A rule said no. |
| Not done | The action was allowed, and the system failed. |
| Not known | The system did not say whether it was done. |
| Left halfway | A datum or a confirmation was missing when the customer left. |
| To sign in the app | The customer had to finish it in the app. |
| Passed to a person | A case was opened for the team. |
| Without an answer | Nothing was answered. |

| A check of the gate | What it means |
|---|---|
| Yes / No | It held, or it did not. The first “No” decided. |
| Not reached | An earlier check had already decided. |
| Waiting for a datum | Something was missing. |
| Could not be checked | The datum could not be read, so it counts as a no. |
| No, but it was authorised | A supervisor made an exception. |

| What you read | What it means |
|---|---|
| “Not recorded” | The conversation is from before this was kept. |
| “The values were not kept: the settings said so.” | Your company chose not to keep them. |
| “Its values and figures were deleted on…” | The time that they are kept has passed. |
| “You have a case of this conversation, so nothing is hidden.” | Use what you see only for that case. |

## What happens next

A finding waits in the inbox of the department until somebody answers it. The answer appears here, under the note. A draft made from here follows the way of any change.

## Common questions

### Why can I not search by the customer's name?

Because searching by name would let anybody follow a person. Ask for the number of the case.

### The fingerprint of an export, what is it for?

It proves that nobody has changed the file. If one letter is different, the fingerprint is different too.

### Is what I see hidden only on the screen?

No. The server does not send it. Looking at the code of the page shows nothing more.

## For whoever maintains it

- `assistant/tracing.py` keeps the events while the customer talks, and deletes the values when their days have passed.
- `desk/masking.py` finds what is personal. It uses the data of that customer and the shapes of accounts, cards and emails.
- The checks have no values if `trace.keep_values` is off. Those of the customer's identity are never kept.
- The pages of the staff use the number of the conversation, never its internal id, which would let somebody go on with it.
- The conversations that `measure.py` invents have a mark, and their own space.
