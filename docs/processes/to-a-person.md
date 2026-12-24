---
title: A request reaches a person
summary: How a conversation passes to a human agent, how it is attended and how it goes back to the chat.
also: [handover, human agent, case, escalate, transfer, supervisor, attend]
code: [assistant/requests.py, assistant/attending.py, desk/cases.py, desk/shift.py, desk/replying.py]
tests: [tests/test_requests.py, tests/test_cases.py, tests/test_shift.py, tests/test_hours.py]
tables: [human_agent]
---
## In short

The customer asks for a person, or a rule says that one has to come in. The chat shows what it will send, and the customer sends it. A human agent takes the case, reads what happened, and answers in the same chat. When they close it, the chat goes back to answering.

## When it begins

| Why | Who decides |
|---|---|
| The customer presses **Person** | The customer |
| The assistant does not have the answer | The assistant offers it, the customer accepts |
| There is a sign of something serious | A rule of the company |
| The action is one that a person does | Its level, or its autonomy in that country |

## The way

| Step | Who | Where | Do customers notice? |
|---|---|---|---|
| 1. Send the request | The customer | The chat | Yes |
| 2. Take it, or give it to somebody | A human agent, or the supervisor | Cases, or Shift | Yes, they see that a person has it |
| 3. Read what happened | The human agent | The case | No |
| 4. Answer and do what is needed | The human agent | The case | **Yes** |
| 5. Close it | The human agent | The case | Yes |

## Step by step

### 1. Send the request
The card says which team will get it, when there are people and exactly what they will receive. The customer can change it before they send it. If nobody speaks their language, they choose another one or the automatic translation.

If it is urgent, there is no card: it is sent at once.
### 2. Take it
The first of the list in [Cases](../screens/cases.md) is the one with the least time left. Press **Take it**. A supervisor can give a case to somebody from [Shift](../screens/shift.md).
### 3. Read what happened
The case has a summary, the conversation, the data of the customer and what can be done. What code checked is apart from what the customer says and from what the AI wrote.
### 4. Answer and do what is needed
| You want to | How |
|---|---|
| Write | Yourself, or **Write a draft** and correct it. Read it in the language of the customer before you send it |
| Change something for them | **Prepare the change**. They confirm it in the chat |
| Do what a rule refuses | [Ask for an exception](exception.md) |
| Do something that needs two people | [Ask for the second signature](two-people.md) |
| Say that a text is wrong | [Report a fault](report-a-fault.md) |
### 5. Close it
Say how it ends: solved, waiting for the customer, or passed to another team. Write what was agreed. The chat will know it if they come back.

## Where it can turn off

| What happens | What to do |
|---|---|
| The promised time is near. | The case goes up in the list, and turns red in Shift when it passes. |
| Nobody speaks that language. | Shift says so. A translation can be used, except for a complaint. |
| Whoever had it leaves. | The supervisor gives it to another person, with what was half written. |
| It is not of this team. | Close it as passed to another team. The new case has everything. |
| The customer goes away before sending it. | There is no case. Nobody of the staff sees it. |

## How it ends

The customer has an answer from a person, and the chat attends them again. If the case was waiting for the customer, it opens again when they write.

## Time limits

| What | How long |
|---|---|
| To answer | What the company says for each kind, in the hours of the team |
| In the invented bank | 15 minutes if it is urgent, 4 hours if somebody cannot pay, and 1 working day for the rest |
| The chat remembers what was agreed | 30<!-- = assistant.attending.REMEMBERED --> days |
| Shift warns that a case is about to be late | 30 minutes before |

## For whoever maintains it

- `assistant/requests.py` builds the card. A `support_case` with `waiting` has not been sent yet, and nobody has to see it.
- `deadlines` in `settings.yaml` has the terms, and `opening` of each department the hours. `assistant/hours.py` counts them, with the public holidays.
- What passes to a person by rule is in the `escalation` pieces, and code counts it, not the model.
- `desk/replying.py` writes the drafts and the translations. Nothing goes out until somebody presses the button that sends.
