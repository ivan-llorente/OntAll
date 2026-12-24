---
title: A customer asks and gets an answer
summary: What happens between the question of a customer and the reply, seen from outside.
also: [question, reply, chat, sources, no answer, language]
code: [assistant/front.py, assistant/agents.py, assistant/knowledge.py]
tests: [tests/test_customer.py, tests/test_poc.py]
---
## In short

The customer writes in their language. The assistant chooses a topic, and code gives it only the signed text of that country. With that it answers, and says where it comes from. If the text does not say it, the assistant does not invent it: it offers a person.

## When it begins

A customer or a visitor writes in the [chat](../screens/chat.md).

## The way

| Step | Who | Where | Do customers notice? |
|---|---|---|---|
| 1. Ask | The customer | The chat | Yes |
| 2. Look for signs of urgency | The program | Inside | Only if there is one |
| 3. Choose the topic | The model | Inside | No |
| 4. Give the text of the country | The program | Inside | No |
| 5. Answer | The model | The chat | Yes |

## Step by step

### 1. Ask
The customer writes as they want. If a number looks like a card or a code, it is hidden before it is kept.
### 2. Look for signs of urgency
A separate call to the model reads the message. It looks for things such as a theft that is happening now. If there is one, code says an approved text and passes the customer to a person. See [A request reaches a person](to-a-person.md).
### 3. Choose the topic
The assistant has a map with the name and the description of each topic, not the answers. It opens the one that fits.
### 4. Give the text of the country
Code brings the articles of that topic, and the products, rules and concepts that they name. It gives only what is published and counts in the country of the customer. What is stopped or has expired is not given.
### 5. Answer
The reply is in the language of the customer. **Where it comes from** opens the original text, with its terms and its last review.

## Where it can turn off

| What happens | What to do |
|---|---|
| The answer changes between countries and it is not known which one. | The chat asks. It never guesses the country from the language. |
| No text says it. | The assistant says so and offers a person. It is counted in [What to fix](../screens/quality.md). |
| Another topic opens. | The customer usually asks again. See [how to correct it](wrong-topic.md). |
| The reply is not right. | The customer presses **Not right**. See [Somebody reports a fault](report-a-fault.md). |
| The model does not answer. | What was written is in the box again. **Person** works without the model. |

## How it ends

The customer has their answer and may go on: ask another thing, [change something](a-change.md) or talk to a person. The conversation is kept, so that it can be [rebuilt](rebuild-a-conversation.md).

## Time limits

| What | How long |
|---|---|
| The content of an open conversation | The one with which it began, except what is stopped |
| The length of a message | 4,000 letters |

## For whoever maintains it

- `assistant/chat.py` has a conversation, and it lives in the database. Any server can take the next message.
- `assistant/knowledge.py` puts together the text of a topic for one country.
- `assistant/noticing.py` is the separate call of step 2. It points, and code decides.
- To look at one from inside, use the [Test bench](../screens/bench.md).
