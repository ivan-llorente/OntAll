---
title: Second signatures
summary: Actions on a customer's data that one person may not do alone, waiting for another.
also: [four eyes, dual control, approve action, second person, expire]
pages: [signatures]
calls: [desk/second_list, desk/second_get, desk/second_answer, desk/second_decide]
permissions: [second_signer]
tables: [second_signature]
code: ["web/app/(staff)/signatures/page.tsx", "web/app/(staff)/signatures/[id]/page.tsx", desk/second.py, assistant/signatures.py]
tests: [tests/test_second.py]
---
## In short

Some actions of a human agent need a second person, such as closing a fraud alert. Here you see what is asked for, what code has checked and what speaks against it. You decide what proves it before you read the opinion of whoever asks.

## Who can open it

Whoever has the permission to give the second signature, for their departments and countries.

<!-- signatures.excluded -->You do not see the requests of a case in which you took part.

## What you see

### The list

<!-- signatures.list -->What is asked for, the country, who asks and the time left. The time is red below five minutes. <!-- signatures.refresh -->The list is read again every 10 seconds.

<!-- signatures.quick -->A notice appears if somebody signs almost everything in a few seconds.

### One request

- <!-- signature.clock -->At the top, how long it has left.
- **What will change** <!-- signature.change -->: the effect on the data of the customer.
- **In favour** <!-- signature.favour -->: only what code has checked, with where it comes from and at what time.
- **Against, or not checked** <!-- signature.against -->: what does not fit, and what nobody has looked at.
- **What proof supports it?** <!-- signature.proof -->: you choose one, or say that none is sufficient.
- What the person who asks says <!-- signature.opinion -->. It only appears after your answer, so that it does not decide for you.

## What you can do

| On the screen | What happens | Who may | Can it be undone? |
|---|---|---|---|
| **Sign it** <!-- signature.sign --> | The gate checks everything again, and **the action runs**. If the customer still has to confirm, it waits for them. | Second signers who took no part in the case | It depends on the action |
| **Ask for more proof** <!-- signature.more --> | The human agent reads which proof is missing. The time goes on. | The same | Yes, you can still decide |
| **Refuse** <!-- signature.refuse --> | Nothing runs. The human agent reads your reason. | The same | They can ask again |

You have to answer what proves it before any of the three. If you say that nothing does, you cannot sign.

## States and messages

| What you read | What it means |
|---|---|
| **Waiting for a signature** | Nobody has decided. |
| **They ask for more proof** | The human agent has to answer. |
| **Signed**, **Refused** | Somebody decided. |
| **Expired** <!-- signature.ended --> | The time passed, or the data of the customer changed. It has to be asked for again. |
| **Withdrawn** | It is not needed any more. |
| **This is not up to date.** | The server did not answer. It tries again by itself. |

## What happens next

The human agent sees the result in [Cases](cases.md) without reloading the page. A signature counts only for that action, that thing and those values.

## Common questions

### How long do I have?

30<!-- = assistant.signatures.MINUTES --> minutes, unless the action says another time.

### Why is the opinion of my colleague hidden?

People tend to agree with what they have just read. Saying first what proves it makes the second signature worth something.

### Does the customer also have to confirm?

Yes, if the action needs it. The second signature does not replace the yes of the customer.

## For whoever maintains it

- Whether an action needs it is in the piece, in `second_signature`. It may be a condition, such as an amount.
- It is the last check of `gate_steps`, and only for human agents.
- `desk/second.py` finds the facts in favour and against. They come from the data and from the conversation, never from the model.
- A change in what the facts were taken from makes the request expire.
