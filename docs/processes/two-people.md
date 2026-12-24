---
title: An action that needs two people
summary: How a second person signs an action on the data of a customer before it runs.
also: [second signature, four eyes, dual control, fraud alert, approve]
code: [desk/second.py, assistant/signatures.py, "web/app/(staff)/signatures/page.tsx", "web/app/(staff)/signatures/[id]/page.tsx"]
tests: [tests/test_second.py]
---
## In short

Some actions are too delicate for one person alone. The human agent asks for a second signature, with what proves it. Another person, who took no part in the case, looks at the facts and decides. Until they sign, nothing runs. When they sign, the gate checks everything again.

## When it begins

In a case, an action needs a second signature. It may be always, such as closing a fraud alert, or only from some amount. The action itself says it.

## The way

| Step | Who | Where | Do customers notice? |
|---|---|---|---|
| 1. Ask for it with proof | The human agent who has the case | The case | No |
| 2. Say what proves it | The second signer | Second signatures | No |
| 3. Sign, refuse or ask for more | The same person | Second signatures | **Yes, if it is signed** |

## Step by step

### 1. Ask for it
Press **Ask for the second signature**. Say why, and choose what proves it.
### 2. Say what proves it
In [Second signatures](../screens/signatures.md), whoever signs sees what will change, what is in favour and what is against. Then they choose which proof supports it. Only after that do they read the opinion of whoever asks.
### 3. Decide
| Button | What happens |
|---|---|
| **Sign it** | The gate checks it again, and the action runs. If the customer has to confirm, it waits for them |
| **Ask for more proof** | The human agent answers. The time goes on |
| **Refuse** | Nothing runs, and the human agent reads the reason |

## Where it can turn off

| What happens | What to do |
|---|---|
| The time passes. | Ask again. |
| The data of the customer changed meanwhile. | The request ends, because what was looked at is not there any more. Ask again. |
| Nothing proves it. | It cannot be signed. Ask for more, or refuse. |
| Nobody else can sign. | Ask a supervisor, or the access administrator for another signer. |

## How it ends

The action is done, with both names. Or it is not, and the reason is written. The human agent sees it in the case without loading it again.

## Time limits

| What | How long |
|---|---|
| To sign | 30<!-- = assistant.signatures.MINUTES --> minutes, unless the action says another time |

## For whoever maintains it

- `second_signature` of an action says when it is needed, and `signature_minutes` for how long the request counts.
- It is the last check of [the gate](../mechanisms/gate.md), and only for human agents. The chat never asks for it.
- Whoever took part in the case cannot sign: `took_part` in `desk/second.py`.
