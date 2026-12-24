---
title: Look into a conversation
summary: How to find out why the assistant said or did something, from the screen to the database.
also: [debug, trace, investigate, wrong answer, why, logs, sql, events, support]
---
## In short

Find the conversation, look at what it opened and at what code decided, and you will know which part failed. Almost always the screen is enough. For the rest, all of it is in the database.

## When to use it

When a reply is wrong, an action was refused or done without a clear reason, or a customer says that something was promised to them.

## Steps

1. Open [Conversations](../screens/conversations.md) and look for the number of the case, the piece, the rule or how it ended.
2. Read, in this order:

| Look at | If it is wrong | Where to go |
|---|---|---|
| The topic that it opened | It chose another topic, or none | [Customers do not reach the right topic](../processes/wrong-topic.md) |
| The pieces that it read, with their version | The text was wrong then | [Change what customers read](../processes/change-an-answer.md) |
| Each check of the gate | A rule says something else | [Change a policy or an action](../processes/change-a-rule.md) |
| What it answered with that | The text was right and it told it wrongly | The rules of the assistant, in `assistant/agents.py` |
| How the action ended | The system did not answer | [Running an action and checking it](../mechanisms/running-actions.md) |

3. Repeat it in the [test bench](../screens/bench.md), with the same words and a customer of the same country. On the right you see what happens inside. It costs money.
4. If it happens again, write a test with it, so that it does not come back: [Correct or write a test](../processes/correct-a-test.md).

### In the database
Each thing that happened is a row of the table `event`, in order. This only reads:

```
docker compose exec db psql -U assistant
```

```
select id, number, started from conversation order by last_at desc limit 10;
select id, body->>'kind' as kind, body from event where conversation = 'THE ID' order by id;
```

There the data of customers is not hidden. Do not copy it anywhere.
### If it is an error of the program
The customer only sees that something went wrong. The cause is in the output of the server, below `Traceback`.

## How to know that it worked

You can say in one sentence which part failed: choosing the topic, the content, the rule, the writing or the system. If you cannot, [Where a failure broke](../mechanisms/diagnosis.md) explains the parts.

## How to go back

Looking changes nothing. If you have changed the data of an invented customer, **Reset data** puts them as they were. It also deletes all the conversations of the company, so do it when you have finished.
