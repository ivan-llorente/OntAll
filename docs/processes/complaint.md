---
title: A formal complaint
summary: From the words of the customer to an answer with its deadline and its next step.
also: [claim, dispute, ombudsman, deadline, formal, answer in writing]
code: [assistant/complaints.py, desk/complaints.py, "web/app/(staff)/complaints/[complaint]/page.tsx", "web/app/(customer)/chat/[[...customer]]/complaints.tsx"]
tests: [tests/test_complaints.py, tests/test_requests.py]
---
## In short

The customer writes their complaint and gets a receipt with a number and a date. Somebody who took no part in the matter investigates it, decides who is right and answers. The answer always says where the customer can go if they do not agree. Code adds that part and nobody can take it out.

## When it begins

A customer presses **Make a complaint** in the chat. A human agent can also open one from a case. It is not the same as **Not right**, which only reports a reply.

## The way

| Step | Who | Where | Do customers notice? |
|---|---|---|---|
| 1. Send it | The customer | The chat | Yes, they get a receipt |
| 2. Take it | A human agent who took no part | Complaints | Yes, “being looked into” |
| 3. Investigate | The same person | The complaint | Only if they are asked something |
| 4. Decide | The same person | The complaint | No |
| 5. Write the answer | The same person | The complaint | No |
| 6. Have it read, if it is needed | A reviewer of that language | Complaints | No |
| 7. Send it and close | Whoever has it | The complaint | **Yes** |

## Step by step

### 1. Send it
The form has what the customer already wrote, for them to correct. It is kept letter by letter. The receipt has the number, the day, their words and by when they will have an answer.
### 2. Take it
In [Complaints](../screens/complaints.md), the late ones are first. If you attended that customer in this matter, you cannot take it.
### 3. Investigate
You see the conversation, what was tried, what they were told and their data now. If something is missing, ask the customer. The deadline goes on meanwhile, unless the rules of the country say that it stops.
### 4. Decide
Say if the customer is right, why, and what is done about it. The customer does not read this.

If something has to be corrected for them, prepare it as in any case. If the fault was in a text, [report it](report-a-fault.md).
### 5 and 6. Write the answer
You can ask the AI for a draft. If nobody of the team speaks the language, a reviewer has to read the translation before it goes out.
### 7. Send it and close
Read the whole text as the customer will get it, and send it. Close the complaint when there is nothing else to do.

## Where it can turn off

| What happens | What to do |
|---|---|
| There is no deadline. | Nobody has signed the rules of that country. The page promises none, and the answer cannot be sent. Tell Risk. |
| Everybody of the team took part. | The supervisor looks for another person. |
| The reviewer sends the text back. | Correct it and ask again. |
| The customer writes two. | Each one has its number and its deadline. |

## How it ends

The customer has the answer in their chat, also another day, with the next step that they have.

## Time limits

| What | How long |
|---|---|
| To answer | What the rules of the country say. In the invented bank, for payments in Spain, 15 working days |
| To go further | What the same rules say. The answer has it written |
| It is in the list of answered | 30<!-- = desk.complaints.KEPT --> days |

## For whoever maintains it

- `complaint_rules` in `company.yaml` has the deadline and the next step of each country. They only count with `signed`.
- A complaint is also a case, so the conversation and the actions are the same.
- `cases.apart` says who took part.
