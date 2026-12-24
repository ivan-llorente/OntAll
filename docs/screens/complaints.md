---
title: Complaints
summary: The formal complaints by deadline, and everything needed to investigate, decide and answer each one.
also: [claim, dispute, deadline, ombudsman, translation, language reviewer, late]
pages: [complaints]
calls: [desk/complaint_list, desk/complaint_get, desk/complaint_take, desk/complaint_note, desk/complaint_translate, desk/complaint_decide, desk/complaint_see, desk/complaint_ask_reading, desk/complaint_read, desk/complaint_answer, desk/complaint_close]
permissions: [language_reviewer]
tables: [complaint, complaint_note, complaint_reading]
code: ["web/app/(staff)/complaints/page.tsx", "web/app/(staff)/complaints/shared.tsx", "web/app/(staff)/complaints/[complaint]/page.tsx", "web/app/(staff)/complaints/[complaint]/own.tsx", "web/app/(staff)/complaints/[complaint]/confirm.tsx", desk/complaints.py, assistant/complaints.py]
tests: [tests/test_complaints.py]
---
## In short

A complaint is a formal message with a number and a deadline. This screen orders them by deadline. Inside each one you see what the customer says and what happened. You decide who is right and you answer. Whoever took part in the matter cannot review it.

## Who can open it

- Human agents, for the complaints of their team and country. <!-- complaints.others -->Those of other teams are only counted.
- Reviewers of a language, only for the answers that they have to read.

## What you see

### The list

<!-- complaints.tabs -->It has four views: **Open**, **Mine**, **Without anybody** and **Answered**. The last one keeps those of the last 30 days.

<!-- complaints.order -->The late ones come first, and then those whose deadline is not known. Each row has the number, the customer, the subject with their words, the country, the language, who has it and by when.

### Inside a complaint

- <!-- complaint.head -->At the top: the subject, the number, the country, the language, the state and the deadline.
- <!-- complaint.words -->**What the customer says**: their exact words. Nobody can change them.
- <!-- complaint.happened -->**What happened**: the conversation step by step, who attended them, what was tried and what they were told.
- <!-- complaint.data -->**Their data now**, as the systems of the company have it.
- **Write to the customer**: the answer, or a question.
- **Decision** and **Notes**, for the staff.
- <!-- complaint.read-by -->**Who has read the answer**, if a reviewer had to read it.
- What you can do for the customer, as in a [case](cases.md). <!-- complaint.basis -->It includes what applied that day and the report of a case.

## What you can do

| On the screen | What happens | Who may | Can it be undone? |
|---|---|---|---|
| **Take it** <!-- complaints.take --> | The complaint is yours. If you cannot take it, the screen says why. | A human agent who did not take part | A supervisor can give it to another person |
| **Translate it into** your language <!-- complaint.translate --> | Translates the words of the customer. The original stays beside. It calls the model, and the button says about how much it costs. | Whoever has it | Nothing changes for the customer |
| **Something that you need from the customer** <!-- complaint.ask-customer --> | Sends a question to the chat of the customer. The complaint waits for them. | Whoever has it | No |
| **Save the decision**, **Save the change** <!-- complaint.decision --> | Keeps whether the customer is right, why, and what is done about it. The customer does not read it. | Whoever has it | Yes, until the answer is sent |
| **Add the note** <!-- complaint.notes --> | Adds a note for whoever investigates. | Whoever has it | No |
| **The answer to the complaint**, and **Send the answer** <!-- complaint.answer --> | Opens the whole text as the customer will read it. Nothing is sent yet. | Whoever has it, with the decision saved | Nothing is sent yet |
| **Send the answer in** the language <!-- complaint.preview --> | Sends it. The customer gets it in the chat and keeps it. | Whoever has it | No |
| **Ask** somebody **to read it** <!-- complaint.readers --> | Appears instead if nobody of the team speaks the language. A reviewer has to read it first. | Whoever has it | Nothing is sent yet |
| **Go back** | Closes the text without sending it. | Whoever has it | Nothing changes |
| **Close the complaint** <!-- complaint.close --> | Ends it once it is answered. What the customer had not confirmed yet is withdrawn. | Whoever has it | No |

### If you review a language

<!-- complaints.to-read -->**Answers for you to read** has the answers that wait for you, with the text from which they were translated.

- **It reads well**: whoever asked can send it.
- **It has to change**: write what is wrong and press **Send it back**. You do not change the text yourself.

## States and messages

| What you read | What it means |
|---|---|
| Received | Nobody has it yet. |
| Looking into it | Somebody has it. |
| Waiting for the customer | They were asked something. The deadline goes on, unless the rules of the country say that it stops. |
| Answered | The answer is sent. It can still be corrected what was promised. |
| Closed | There is nothing else to do. |
| **Nobody can review this complaint** <!-- complaints.nobody --> | Everybody of the team took part in it. A supervisor has to find another person. |
| A red notice in place of the end of the answer <!-- complaint.blocked --> | The deadline of the country, or the text of the next step, is missing. The answer cannot be sent. |
| “Code adds this at the end, and it cannot be taken out” <!-- complaint.next-step --> | Where the customer can go if they do not agree, and until when. It comes from the rules of the country. |

<!-- complaint.refresh -->If the complaint is yours, the page looks for news every 10 seconds. You do not lose what you are writing.

## What happens next

The customer reads the answer in [their chat](chat.md), also another day. If the fault was in the content, report the piece from here, so that somebody corrects it.

## Common questions

### Why can I not take a complaint of my team?

Because you attended that customer in the matter. Somebody else has to look at it.

### Why is there no deadline?

Nobody has signed the complaint rules of that country. Until then the product promises no date, to the customer or to you.

### Does the customer see my decision?

No. They read only the answer. The decision and the notes stay with the staff.

## For whoever maintains it

- A complaint is also a case, so the conversation and the actions are those of `reply.tsx` and `doing.tsx`, in `web/app/(staff)/cases/`.
- `complaint_rules` in `company.yaml` has the deadlines and the next step of each country. They count only with `signed` filled in.
- `cases.apart` says who took part, and `shift._able` who can have it.
- `_order` in `desk/complaints.py` is the order of the list.
