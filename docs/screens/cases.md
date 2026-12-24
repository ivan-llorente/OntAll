---
title: Cases
summary: The conversations that the chat could not solve, and everything needed to finish them.
also: [human agent, handover, customer service, reply, escalation, support, ticket]
pages: [cases]
calls: [desk/case_list, desk/case_get, desk/case_take, desk/case_keep, desk/case_prepare, desk/case_close, desk/case_report, desk/case_moved_seen, desk/case_draft, desk/case_translate, desk/case_translate_talk, desk/case_send, desk/exception_ask, desk/second_ask, desk/second_reply]
permissions: [care]
tables: [support_case, case_action, case_help, case_message, case_moved, fault_report]
code: ["web/app/(staff)/cases/page.tsx", "web/app/(staff)/cases/[case]/page.tsx", "web/app/(staff)/cases/doing.tsx", "web/app/(staff)/cases/reply.tsx", "web/app/(staff)/cases/shared.tsx", desk/cases.py, desk/replying.py, desk/leaks.py, assistant/attending.py]
tests: [tests/test_cases.py]
---
## In short

A case is a conversation that the chat passed to a person. This screen gives you the list of your team and, inside each case, what happened, what is known and what you may do. The AI can write a draft of the reply. Only you send it.

## Who can open it

Human agents: whoever has the permission to attend cases. You see the cases of your own team, in your own country. <!-- cases.hidden -->The cases of others are only counted, and you cannot see what is in them.

If you are not a human agent in the systems of the company, you can read a case but do nothing in it.

## What you see

### The list

<!-- cases.tabs -->Three tabs, each with its count: **My team's**, **Mine** and **Without anybody**. Urgent cases go first, and then those with the nearest time.

| Column | What it says |
|---|---|
| **Customer** <!-- cases.table --> | Who it is, with the number of the case, the team and the country. |
| **What they need** <!-- cases.need-origin --> | One sentence, and where it comes from: **Their words**, **Summed up by the AI** or **Written by code**. A summary of the AI may be wrong. |
| **Language** | The one in which the customer writes. |
| **State** <!-- cases.marks --> | **Open** or **Waiting for the customer**, with marks for urgent, complaint, an exception and test. |
| **Answer before** <!-- cases.due --> | The time promised to the customer. It is red if it has passed. |
| **Who has it** | A name, **You**, or the button **Take it**. |

<!-- cases.moved -->If a supervisor gave you a case or took one from you, a notice says so above the list. <!-- cases.reported -->Below the list, **What you have reported** shows the faults that you reported and what was decided. <!-- cases.empty -->If there is no case, it says why the list is empty.

### Inside a case

<!-- case.head -->The top says who the customer is, their country and language, the team and the promised time. <!-- case.hidden-notice -->A red notice appears if the customer wrote something secret, such as a card number. It was hidden. Below there are three parts.

**What happened in the chat**, on the left:

- **Asks for** <!-- case.asks -->is what the customer wants, in a sentence.
- **Checked at** <!-- case.checked -->is what the systems of the company say, with the time. You can trust it.
- **Do not tell the customer** <!-- case.do-not-tell -->marks what is only for you.
- **Said by the customer, not checked** <!-- case.said -->is only their word. <!-- case.reach -->It also says how to reach them.
- **What was tried** <!-- case.tried -->has the actions that the chat tried, and **Already told** the fixed texts that they have read.
- **Before, in** another team <!-- case.before -->appears if somebody passed you the case, with what they did.

**The conversation**, in the middle: <!-- case.messages -->the messages, with the original and its translation, and the reply that you are writing. <!-- case.refresh -->New messages come in by themselves every 10 seconds.

**What it is based on**, on the right: <!-- case.basis -->the pieces that the chat used, with their version. It warns if a piece is stopped, is internal or has changed since. <!-- case.team -->Below are the actions, and what else the team has: services, hours and telephone.

## What you can do

| On the screen | What happens | Who may | Can it be undone? |
|---|---|---|---|
| **Take it** <!-- cases.take --> <!-- case.take --> | The case is yours. The others see your name. | Human agents of the team | A supervisor can give it to somebody else |
| **Got it** | Takes away the notice of a case that was moved. | Whoever it is for | No |
| **Read again** | Reads the data of the customer once more, and marks what changed. | Whoever sees the case | It changes nothing |
| **See what happened inside** <!-- case.inside --> | Opens the conversation step by step. | Whoever may see conversations | It changes nothing |
| **Translate it into** your language <!-- case.translate-talk --> | The AI translates the messages. It costs money, and the button says how much. | Whoever has the case | It changes nothing |
| **Write a draft** <!-- case.draft --> | The AI writes a reply. The customer does not get it. It costs money, and the button says how much. | Whoever has the case | Yes, **Put back what I had written** |
| **Use the last draft** <!-- case.draft-last --> | Brings back the last draft of the AI, without paying again. | Whoever has the case | Yes, delete it |
| **See in** their language <!-- case.translate --> | Translates your reply, and translates it back so that you can check it. It costs money. | Whoever has the case | It sends nothing |
| **Send in** their language <!-- case.send --> | **The customer gets the reply.** | Whoever has the case | No |
| **Send it as it is written** | **The customer gets it** without a translation. You say in which language it is. | Whoever has the case | No |
| **Prepare the change** <!-- case.prepare-chat --> | The customer gets a card in the chat. Nothing changes until they confirm it. | Whoever has the case, if the action is **Allowed** | They can say no |
| **The customer has confirmed by phone**, **Do it now** <!-- case.prepare-phone --> | **The action runs at once.** It is noted that you say that they confirmed. | The same | It depends on the action |
| **Ask them to prove who they are** <!-- case.prove --> | The customer gets the question in the chat. | The same | No |
| **Ask for authorisation** <!-- case.exception --> | Asks a supervisor for an exception to a policy. It counts for one hour, once, and only for exactly that. | Whoever has the case, if the policy admits exceptions | No |
| **Ask for the second signature** <!-- case.second --> | Asks another person to sign. You say why, and what proves it. Until they sign, nothing runs. | Whoever has the case | The request ends by itself |
| **Prepare it**, **Ask for that** | Goes on with what the supervisor authorised, or asks for the amount that they proposed. | Whoever has the case | As the action |
| **Answer**, **Send it** | Replies to whoever has to sign, if they ask for more. The time goes on. | Whoever has the case | No |
| **Report a fault**, **Report it** <!-- case.report --> | Says that a piece is wrong. Customers notice nothing. Whoever looks after the piece gets it. **It can do harm now** also tells whoever is on call. | Whoever sees the case | No |
| **Close or leave the case**, **Save it** <!-- case.close --> | Ends the case or leaves it waiting, with a sentence of what was agreed. | Whoever has the case | It opens again if the customer writes, when it waits for them |

### What the marks of the actions mean

<!-- case.actions -->**What you can do** lists the actions on what the customer has. Each one has been through [the gate](../mechanisms/gate.md):

| Mark | What it means |
|---|---|
| **Allowed** | You can prepare it. It says whether the customer has to confirm it or prove who they are. |
| **Blocked** | A rule refuses it. **See the policy** shows which one. |
| **Another team** | Only people of another department or country may do it. |
| **Needs a datum** | Something has to be filled in first, such as an amount. |
| **Stopped** | Somebody stopped it for everybody. |

<!-- case.prepared -->What was already prepared is listed above the actions, with how each one is.

### What is checked in your reply

- <!-- case.draft-basis -->Each sentence of a draft has the number of the piece that it comes from. **Without a source** means that nothing supports it.
- What you write yourself is not checked against anything.
- <!-- case.never-promise -->**This may promise what must never be promised** asks you to change the sentence, or to say why it can be sent. Your reason is kept.
- <!-- case.figures -->If the figures of the translation are not those of your text, it warns you.
- <!-- case.internal -->A translation with an internal sentence cannot be sent.

## States and messages

| State | What it means |
|---|---|
| **Open** | Somebody has to answer. |
| **Waiting for the customer** | It is still yours. It opens again when they write. |
| **Passed to another team** | It is closed here. The other team has a new case with everything that there was. |
| **Solved** | It is closed. The chat will know what was agreed if they come back. |

| What you read | What to do |
|---|---|
| **It has changed since you read it** | The data of the customer moved. Read what changed before you go on. |
| **Somebody has changed this case meanwhile** | Open it again. Your text is still there. |
| **You have changed the text since this translation** | Translate it again. Only the text that you have seen translated can be sent. |
| **This case exists, but it is of another team or country** | You cannot open it. |

## What happens next

The customer reads your reply in the same chat. If you close the case as solved, the chat goes back to answering them. It remembers what was agreed for 30<!-- = assistant.attending.REMEMBERED --> days.

<!-- case.to-complaint -->A case that is a formal complaint opens in Complaints, which has its own way of ending.

## Common questions

### Does the AI ever send something by itself from here?

No. It writes when you press its button, and nothing goes out until you press the one that sends.

### What if I leave with a reply half written?

<!-- case.kept -->It is saved with the case a second after you stop writing. Whoever takes the case next finds it, with your name.

### Why is an action blocked if the customer is right?

The gate only looks at the rules. If the rule admits exceptions, ask for authorisation. If the rule is wrong, report a fault.

### How long can I write?

A reply has up to 4,000 letters. A closing sentence has up to 500<!-- = desk.cases.SENTENCE --> and the note of a fault up to 1,000<!-- = desk.cases.NOTE -->.

## For whoever maintains it

- `case.now` has the pieces that are published today, and `case.then` those that the chat went by in that conversation.
- The page never decides. `desk/cases.py` says in `can` what each action answers, and asks the gate again when it is prepared and when it runs.
- Every call carries `before`, what the page had read. If the case changed since, the server answers 409 and the page reads it again.
- `desk/replying.py` has the three uses of the model: draft, translation of the reply and translation of the conversation. They work with the pieces that are published now.
- `desk/leaks.py` looks for internal sentences in what goes to the customer.
- A second signature lasts 30<!-- = assistant.signatures.MINUTES --> minutes unless the action says another time.
- `assistant/attending.py` is what the chat itself needs from cases: closing them, and remembering them.
