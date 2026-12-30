---
title: The way of a message
summary: Everything that happens between a message of a customer and the reply, in order.
also: [request, flow, life of a message, agent, llm, model calls, architecture]
code: [assistant/chat.py, assistant/agents.py]
tests: [tests/test_poc.py, tests/test_customer.py]
tables: [record]
---
## In short

Each message goes through the same steps. Code hides numbers, a small call to the model looks for signs of urgency, and the assistant opens topics and writes. If it asks for an action, the gate decides. Code writes what really happened and saves it all.

## The problem it solves

A model that does everything at once cannot be checked. Here each step has one task and leaves its trace. That way you can say which one went wrong, and what must never fail is done by code.

## How it works

| Step | Who does it | What comes out |
|---|---|---|
| 1. Hide numbers of cards and codes | Code | A text that can be kept |
| 2. Look for signs | The model, in a call of its own | Signs, language and a summary |
| 3. Decide if a person has to come in | Code | The conversation goes on, or it passes |
| 4. Choose a topic from the map | The model | The name of a topic |
| 5. Give what the topic has in that country | Code | Signed texts |
| 6. Write the reply, or ask for an action | The model | A text, or a request |
| 7. Check the action | Code, [the gate](gate.md) | Yes, no or a question |
| 8. Say what it used | The model, and code believes only what it opened | The sources of the reply |
| 9. Save and show | Code | The message, and its trace |

Steps 4 to 7 may happen several times in the same message.
### What the assistant can ask for
| Request | What it does |
|---|---|
| Open a topic | Brings its articles, products, rules and services |
| Read the data of the customer | Only their own, as they are now |
| Pass to a team | Prepares the request for a person |
| Each action of the company | Goes to the gate first |
| Say what it used | Notes which pieces the reply rests on |

It cannot ask for anything else.
### If the model writes nothing
Some models say what they used and end, as if they had already answered. Code sees that there is nothing to read and asks once more for the answer. If there is none again, it counts as a model that has failed: the page says so and the customer can try again.
### If the model and the code do not agree
Code wins. If an action was not done, the text that the model had written is not shown, because it could say that it was. The customer reads only what code says.

## An example

A customer writes in French that they want to change their telephone. The small call finds no sign of urgency. The assistant opens the topic of personal data, and asks for the action with the new number. The gate asks for a stronger proof of identity, and then for the confirmation. Code changes it, reads it again and says that it is done.

## What it does not do

- It does not keep anything in the memory of the server. Another server can take the next message.
- It does not promise that the model writes well. That is what [the tests](evaluation.md) are for.

## Where you see it

- In [Conversations](../screens/conversations.md), each message shows these steps.
- In the [Test bench](../screens/bench.md), you see them while you write.
- In the interactive tour of How it works, one request is followed step by step.

## For whoever maintains it

- `Conversation.send` in `assistant/chat.py` begins the turn. `_run` calls the agent, and `_result` puts together what is shown.
- `assistant/agents.py` makes one tool for each action piece. A new action needs no change there.
- Two agents are built in the same way: the one for customers and the one that helps the staff.
- What the model has to know of something that code did reaches it as `[From the system]` in the next message.
- `_blank` says whether a turn has left nothing to read, and `BLANK` is what the model is told then.
