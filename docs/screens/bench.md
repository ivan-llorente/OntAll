---
title: Test bench
summary: Talk to the assistant as an invented customer, and see every step that it takes inside.
also: [try, chat, simulate, trace, demo, inside, sandbox, reset]
pages: [bench]
calls: [info, customer, start, message, answer, news, reset, chat/send]
code: ["web/app/(staff)/bench/[[...customer]]/page.tsx", "web/app/(staff)/bench/[[...customer]]/talking.tsx", "web/app/(staff)/bench/[[...customer]]/talk.ts", web/parts/change.tsx, web/parts/trace.tsx, server.py]
tests: [tests/test_web.py, tests/test_poc.py, tests/test_confirm.py]
---
## In short

The test bench is where you try the assistant without any risk. You write as an invented customer. Beside the conversation you see what happened inside: what the model did, what the code decided and what data was read.

## Who can open it

Whoever has any permission in the company. It works with invented customers, never with real ones.

## What you see

- <!-- bench.customers -->**Talk as a customer**, at the side: the invented customers and their country.
- The conversation in the middle. <!-- bench.examples -->Some examples to begin with. <!-- bench.approved -->Texts that the model did not write say “Approved text, added by code”.
- <!-- bench.inside -->**What happened inside**: each step, with a label that says who did it: Model, Code, Data or Person. <!-- bench.inside-open -->Some steps have a link, for example to the case that was created.
- <!-- bench.identity -->The state of the identity check.
- **What the chat can see of this customer now**: their data in the simulated systems of the company. It changes when an action is done.

## What you can do

| On the screen | What happens | Who may | Can it be undone? |
|---|---|---|---|
| **Send** <!-- bench.send --> | The assistant answers. It calls the model and costs money. | Whoever opens it | No |
| **Verify in the app (simulated)**, **Fail the check (simulated)**, **The service does not answer (simulated)** | Imitates what the customer would do in the app. | Whoever opens it | You can ask again |
| **Confirm**, **Do nothing** <!-- bench.confirm --> | Says yes or no to the change of the card. If the card allows it, you can correct the value first. | Whoever opens it | Only with another change |
| **Simulation: when asked, the company's system** <!-- bench.system --> | Chooses how the simulated system behaves: it answers, it refuses, or it stays silent, having done it or not. | Whoever opens it | Yes |
| **Send request**, **Choose the language** <!-- bench.request --> | Sends to a person what the assistant prepared, in the language chosen. | Whoever opens it | No |
| **New conversation** <!-- bench.new --> | Begins again with the same customer. The data stays as it is. | Whoever opens it | No |
| **Write a test with it** <!-- bench.write-test --> | Opens a new test with the questions of this conversation. | Whoever may write tests | Yes, until it is saved |
| **See it as the customer** <!-- bench.as-customer --> | Opens the [customer's chat](chat.md), without what happens inside. | Whoever opens it | Nothing changes |
| **Reset data**, **Delete and reset** <!-- bench.reset --> | Deletes all the conversations, cases and customers' reports of the company. The data of its customers goes back to the beginning. | Whoever opens it | No |
| **Keep everything** | Closes the warning without deleting. | Whoever opens it | Nothing changes |

## States and messages

| What you read | What to do |
|---|---|
| A notice that nobody answers yet <!-- bench.no-key --> | There is no key of a model. The [home page](home.md) says how to set one. |
| “There is no such customer.” <!-- bench.no-customer --> | Pick one of the list. |
| “Wait until the assistant has answered.” | A reply is on its way. Try when it ends. |
| “Not confirmed” | You wrote something else instead of answering the card, so nothing was done. |
| “Read again at …” | The simulated system did not answer. The code read the data later to know how it ended. |
| “See what is stopped” <!-- bench.stopped-link --> | Somebody of the staff has stopped that content or action. The link opens it. |

## What happens next

If the reply is wrong, press **Write a test with it**, so that the failure is asked again after each change. If the assistant passed you to a person, the case is in [Cases](cases.md).

## Common questions

### Do these conversations count in the figures of quality?

No. A conversation of the test bench is marked as a test, so no figure of customers counts it.

### Do I lose the conversation if I go to another page?

<!-- bench.kept -->No. It is still there when you come back, until you load the page again in the browser.

### Why does it ask me to confirm twice?

It does not. First it checks who you are, if the action needs it. Then it asks whether you want that change. [The gate](../mechanisms/gate.md) says why.

## For whoever maintains it

- Its folder is `web/app/(staff)/bench/`. `talk.ts` is the conversation: what is said, what happens inside and the calls. `talking.tsx` shows it, and `page.tsx` puts the customers and the buttons around it.
- `talk.ts` keeps each conversation in memory, by company and customer, apart from what is on the screen. That is why it goes on while you are on another page.
- `App.start` in `server.py` marks the conversation as a test. The customer's chat does not.
- While something is not confirmed, the page asks for news every 3 seconds.
