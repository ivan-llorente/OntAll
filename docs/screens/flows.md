---
title: Flow cases
summary: The cases of OntAll Flows, how to start one, and what to do when one waits for you.
also: [workflow, operations, back office, refund, unrecognised charge, new phone, fraud, dispute, invoice, start a case, approve, prove identity, code]
pages: [flows]
calls: [desk/flows_list, desk/flows_get, desk/flows_start, desk/flows_do, desk/flows_sign, desk/flows_prove, desk/flows_identify, desk/flows_fill, desk/flows_answered, desk/flows_again, desk/flows_close]
tables: [flow_case, flow_step, flow_effect]
code: ["web/app/(staff)/flows/page.tsx", "web/app/(staff)/flows/[case]/page.tsx", web/parts/flow.ts, desk/flows.py, flows/running.py, flows/store.py, flows/systems.py]
tests: [tests/test_flows.py, tests/test_flows_of_the_bank.py, tests/test_noticing.py, tests/test_flows_changed_phone.py]
---
## In short

Here is the work of operations that goes on by itself. Each case does what the rules let the program do. It stops when it needs a person, a signature, proof of who the customer is or an answer. You see what it did, what it waits for and what is left.

## Who can open it

Human agents, for the cases of their departments and countries. To sign, also the permission of the second signature.

A review can send the cases that cannot go on to somebody else, such as Risk. They open them from the [inbox](inbox.md), and only while the case is stuck. See [Who looks at what happens](../mechanisms/who-looks.md).

## What you see

### The list

- <!-- flows.start -->**Start one**: the flows of your teams. The customer is known in one of three ways. You say who it is for. Or an email arrives, and its address proves nothing. Or it begins on its day, with no customer.
- <!-- flows.yours -->**They wait for you**: what you may decide or sign, and what needs your help.
- <!-- flows.rest -->**The rest**: what goes on without you, and what has ended. <!-- flows.refresh -->The list is read again every 10 seconds.

### One case

- <!-- flow.way -->**The way**: each step that was done, with who did it: the model, the code, a person or a datum that arrived. In a frame, what it waits for. Below, what is left.
- <!-- flow.forecast -->What is left comes out of the cards with what is known now, so it can change after each step.
- <!-- flow.known -->**What is known**: the data of the case, and how sure we are of who the customer is.
- <!-- flow.systems -->**What the systems did**: payments, blocked cards, emails, questions in the app, alerts and codes. They are simulated. An alert or a new telephone does stay in the invented customer, and the assistant sees it.

## What you can do

| On the screen | What happens | Who may | Can it be undone? |
|---|---|---|---|
| **Start**, and **Start the case** <!-- flows.begin --> | The case begins and goes on as far as it can. | Who attends that team in that country | It can be closed by hand |
| **See its steps** <!-- flows.steps --> | Opens the [process](processes.md) as its cards say it. | The same | Nothing changes |
| **Do this step**, or one of its answers such as **Accepted** <!-- flow.do --> | The gate checks it again and the step is done. | Whom the rules let | No |
| **Sign it**, **Do not sign** <!-- flow.sign --> | With the signature the step is done. Without it, nothing is done and it can be asked for again. | Second signers who took no part in the case | No |
| **Check the code** <!-- flow.prove --> | If it is right, the customer has proved who they are. | The team | No |
| **It is them** <!-- flow.identify --> | Says whose message it is. They still have to prove it. | The team | No |
| **Go on with this** <!-- flow.fill --> | You write what the model did not find in the text. | The team | No |
| **They answer**, with one of the answers if the card has them, and **The days pass** <!-- flow.answered --> | Simulates what happens outside. | The team | No |
| **Try once more** <!-- flow.again --> | Asks a system again, or the rules if they have changed. Nothing is paid twice. | The team | Yes |
| **Close the case** <!-- flow.close --> | Ends it, with your reason. | The team | No |

## States and messages

| What you read | What it means |
|---|---|
| **Waits for a person** | The next step is of somebody of the team. The frame says who may do it. |
| **Waits for a signature** | Somebody else has to sign. |
| **Waits for the customer to prove who they are** | A code went to the contact that we already had. There are 3<!-- = flows.running.TRIES --> tries. |
| **Waits for an answer** | Somebody outside was asked something. |
| **Needs help** | No rule lets anybody go on, a system did not answer or a datum is missing. |
| **Finished**, **Closed by hand** | It has ended. |

## What happens next

A case that needs help is also in the inbox of whoever looks at it. When it needs help because no rule says what to do, look at **Questions for operations** in [Processes](processes.md). It is better to write the rule once than to close each case by hand.

## Common questions

### Why can I not pay what I started?

The invented shop and the invented bank have a rule: whoever registered a case does not pay it. The frame says which rule stops you and who may do it.

### Why does it ask for proof if I said who the customer is?

You vouch for them, and for most steps that is enough. Some steps ask for more, such as a refund of more than 100 €. Each step says it in its card.

## For whoever maintains it

- `desk/flows.py` has the calls. Each one checks the permission on the case before it does anything, and `flows/running.py` asks the gate again.
- Only the simulated systems know the code that the customer gets. The page shows it among what the systems did, because there is no telephone here.
- [How a flow goes on](../mechanisms/flows.md) explains the rest.
