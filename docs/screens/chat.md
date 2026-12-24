---
title: The customer's chat
summary: What a customer sees and can do, from the first question to a formal complaint, also without signing in.
also: [customer, visitor, representative, theft, fraud, person, complaint, language, source, emergency, confirm]
pages: [chat]
calls: [chat/open, chat/start, chat/message, chat/answer, chat/simpler, chat/news, chat/prepared, chat/person, chat/country, chat/send, chat/complaint, chat/complain, chat/complaint_reply, chat/urgent, chat/contact, chat/report]
tables: [urgent_warning]
code: ["web/app/(customer)/chat/[[...customer]]/chat.tsx", "web/app/(customer)/chat/[[...customer]]/talk.ts", "web/app/(customer)/chat/[[...customer]]/speech.ts", "web/app/(customer)/chat/[[...customer]]/messages.tsx", "web/app/(customer)/chat/[[...customer]]/request.tsx", "web/app/(customer)/chat/[[...customer]]/complaints.tsx", "web/app/(customer)/chat/[[...customer]]/shared.tsx", web/parts/change.tsx, assistant/front.py, assistant/requests.py, assistant/complaints.py, assistant/hiding.py]
tests: [tests/test_customer.py, tests/test_visitors.py, tests/test_requests.py, tests/test_confirm.py]
---
## In short

This is the page of the customer. They ask in their language and get the answer of their country, with where it comes from. They can confirm a change, talk to a person whenever they want and make a formal complaint. Nothing of what happens inside is shown.

## Who can open it

Anybody. The sign-in is simulated: you choose who you are in a list.

- <!-- chat-pick.customers -->**A customer**: one of the invented customers, with their country.
- <!-- chat-pick.visitor -->**A visitor**: “I am not a customer or have not signed in”.
- <!-- chat-pick.representative -->**A representative**: “I am writing for another person”.

A visitor and a representative only get public information. The chat reads no customer data for them and does nothing in anybody's name.

## What you see

Every text that is not a reply comes from the content of the company, in nine languages. The names here are those of English.

- <!-- chat.sign-in-bar -->A line for whoever is testing: who you are, **Change** and **Test bench**.
- <!-- chat.hello -->The greeting. It says that it is an artificial intelligence and that it can make mistakes.
- <!-- chat.contract-country -->The country of the contract. For somebody who has not signed in, <!-- chat-visitor.notice -->“You have not signed in”, with a link to do it.
- The messages, and under each reply where it comes from.
- <!-- chat.person-writes -->What a person of the team writes, in the same conversation. If it was translated, the original is always there too.
- <!-- chat.complaint-state -->Each complaint, with its state: received, being looked into, waiting for you or answered. It is there again another day.
- <!-- chat-representative.notice -->For a representative, a text that says what can be explained and why nothing of the other person can be shown.

### Where an answer comes from

<!-- chat.source -->**Where it comes from** opens the original text in English, with its terms, its last review and its public links. <!-- chat.looked -->If no text was used, it says which topics it looked at.

### The card of a change

<!-- chat.confirm -->Before a change, a card says how it is now, how it will be and what to know about it. The code writes the card, never the model. <!-- chat.result -->When it ends, another card says if it was done, if it was not, or that it is not known yet. It has the time at which the data was read again.

### The card of a request

<!-- chat.request -->When a person has to do it, a card says which team, when there are people, and exactly what they will receive. <!-- chat.person-hours -->The hours are those of the country. If your browser is in another time zone, it says both. Nobody of the team sees the request until the customer sends it.

## What you can do

| On the screen | What happens | Who may | Can it be undone? |
|---|---|---|---|
| **Send** <!-- chat.send --><!-- chat-visitor.send --><!-- chat-representative.send --> | The assistant answers. It calls the model and costs money. The Enter key sends, and Shift with Enter makes a new line. 4,000 letters at most. | Everybody | No |
| **Language** <!-- chat.language --> | Chooses the language of the replies: the one I write in, or a fixed one. <!-- chat.page-language -->The texts of the page follow it. | Everybody | Yes |
| **Say it more simply** <!-- chat.simpler --> | Says the last reply again in easier words. It calls the model and costs money. | Everybody | No |
| **Not right** <!-- chat.not-right --> | Reports a reply: it is not true, it does not answer me, or I do not understand it. A note is optional. | Everybody | You can send it again with another reason |
| **Yes, go ahead**, **Do nothing** | Answers the card of a change. The first button may have the name of the action. Some cards let you correct the value. | Customers | Only with another change |
| **I confirm in the app (simulation)**, **It fails (simulation)** <!-- chat.identity --> | Imitates the identity check of the app. A third button imitates that the service does not answer. | Customers | You can ask again |
| **Person** <!-- chat.person --><!-- chat-representative.person --> | Passes the conversation to a person. It works without the model, and while the assistant is writing. | Everybody | No |
| **Theft or fraud** <!-- chat.theft --> | Asks if it is happening now. **Yes, now** sends it to the urgent team at once. | Everybody, if the company has that team | No |
| **Send request** <!-- chat.request-number --> | The team gets the case, and you get its number. | Everybody | No |
| **Change** <!-- chat.request-edit --> | Lets you write what you want again before you send the request. | Everybody | Yes, until it is sent |
| **Make a complaint**, **Send the complaint** <!-- chat.complaint --> | Opens a form with what you wrote, for you to correct. It is sent letter by letter, with 4,000 letters at most. | Customers | No |
| **Copy** <!-- chat.complaint-receipt --> | Copies the receipt, with the number, the date and your words. | Customers | Nothing changes |
| **Talk to a manager** <!-- chat.refused-options --> | Appears when something was refused. The request says that you want a manager. | Customers | No |
| **Country** <!-- chat-visitor.country-change --> | Chooses another country and answers the last question again for it. It calls the model. | Who has not signed in | Yes |

### To reach a person

1. Press **Person**. <!-- chat.person-team -->If it is not clear which team, choose one or say that you do not know.
2. Read the card, and change it if you want.
3. <!-- chat.request-language -->If the team does not speak your language, choose one of theirs or the automatic translation.
4. Press **Send request**.

### To warn of a theft without signing in

1. <!-- chat-visitor.warning-now -->Press **Theft or fraud** and say if it is happening now. If it is, the chat says at once what to do.
2. <!-- chat-visitor.warning-what -->Say what happened. You get the advice for it.
3. <!-- chat-visitor.warning-contact -->Leave a name and a telephone. They are only for the case.

The chat blocks nothing by itself, because it does not know who you are.

## States and messages

| What you read | What it means |
|---|---|
| “I could not answer. Try again, or ask for a person.” <!-- chat.kept-text --> | The model or the server failed. What you wrote is in the box again. |
| “Not confirmed” <!-- chat.not-confirmed --> | You wrote something else instead of answering the card, so nothing was done. |
| “I have hidden a number that looked like a card or a code.” <!-- chat.hidden-numbers --> | It was hidden before it was kept or sent to the model. |
| The approved text of an emergency <!-- chat.emergency --> | It comes before anything else, and closes any open window of the page. |
| “Your request is already with a person” <!-- chat.person-already --> | Somebody has the case. You do not need to ask again. |
| “It depends on the country. In which one would you open it?” <!-- chat-visitor.country-asked --> | The answer changes between countries. The code asks. It never guesses it from the language. |
| A telephone to call <!-- chat-visitor.warning-call --> | There were more than 5<!-- = assistant.systems.WARNINGS --> warnings from the same browser in an hour, so this one was not sent. |
| “I cannot confirm this now” <!-- chat.stopped --> | The staff has stopped that content, or its review date has passed. If they wrote a text for it, you read that one. |
| “We will answer you by …” <!-- chat.complaint-promise --> | The deadline of a complaint. If the rules of the country are not signed, it says that there is none yet. |
| “To go on, we need you to answer this.” <!-- chat.complaint-reply --> | The team asks something about the complaint. Answer in the form of its card. |

## What happens next

- <!-- chat.not-right-after -->A reply that is not right goes to whoever corrects the content. It gives no answer to the customer, so the page offers a person and, to a customer, a complaint.
- A request opens a case in [Cases](cases.md).
- A complaint goes to [Complaints](complaints.md), with its number and its deadline.
- <!-- chat.watch -->A change that is not known yet is looked at again by itself. The page says how it ended without you writing.
- <!-- chat.person-prepares -->A person may prepare a change or an identity check. It appears in the chat, and nothing changes until the customer confirms it.

## Common questions

### Why does the chat say no to something that a person could do?

Because the company has not given the chat that permission, or a rule stops it. [The gate](../mechanisms/gate.md) explains the order of the checks.

### What if a customer says that they write for somebody else?

<!-- chat-representative.turned -->From then on they are treated as a representative: no data and no changes, only general information and a person.

### In which language does it begin?

A customer begins in the main language of their country. <!-- chat-visitor.language-browser -->A visitor begins in the language of the browser, if the company has it.

### Can I send two complaints at once?

One form at a time. When the first is sent, you can write another. <!-- chat.complaint-hidden -->If a number had to be hidden, you see the text again before it is sent.

## For whoever maintains it

- <!-- chat-pick.missing -->`open_page` in `assistant/front.py` says what the page needs, and what is missing if the published content is too old for it.
- `CALLS` in the same file is all that a customer can ask for. It never returns rules, steps or reasons of a failure.
- Its folder is `web/app/(customer)/chat/`. `talk.ts` is the conversation and all that it asks of the server. `speech.ts` says the fixed texts, the dates and the hours in the language of now. The other files show each thing.
- What has already been said stays in its language. What is of the page itself, such as its buttons, changes when the customer picks another one.
- The fixed texts are `interface_texts` in `languages.yaml`. A new one is needed in the nine languages.
- The page asks for news every 3 seconds while something is being checked, and every 5 while a person has the case.
- `assistant/hiding.py` is a net and not a guarantee: a number written in words goes through.
- `WARNINGS` in `assistant/systems.py` limits the warnings of one browser. The browser sends a random name that says nothing of who it is.
