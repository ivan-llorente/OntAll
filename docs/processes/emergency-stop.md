---
title: Stop something at once
summary: How one person takes an answer or an action away from customers, and how it comes back.
also: [stop, emergency, withdraw, incident, resume, restore, wrong answer, harm]
code: [desk/stopping.py, assistant/stops.py, web/parts/stopping.tsx]
tests: [tests/test_stopping.py]
calls: [desk/stop_seen]
---
## In short

If something published is doing harm, one person stops it, without waiting for anybody. Customers stop getting it from their next message, also in open conversations. To use it again, another person has to sign. If you are not sure and it may do harm, stop it: it can come back.

## When it begins

Somebody sees that an answer is wrong and may do harm, or that an action does what it should not. It can also be a report with **It can do harm now**.

## The way

| Step | Who | Where | Do customers notice? |
|---|---|---|---|
| 1. Stop it | The owner, the reviewer of the country, Risk or whoever is on call | Content, Versions or Autonomy | **Yes, at once** |
| 2. Say who looks at it, and why | Whoever takes care of it | The same place | No |
| 3. Choose how it comes back | The owner, the reviewer of the country or Risk | The same place | It depends |
| 4. Sign | Another person | The same place, or their inbox | **Yes** |

## Step by step

### 1. Stop it
Open the piece in [Content](../screens/content.md) and press **Stop now**. An action is stopped in the same way, also from [Autonomy](../screens/autonomy.md). Choose the countries. The reason can wait.

The panel shows what customers will hear meanwhile. Usually it says that this cannot be confirmed now, and offers a person.

With an action, no change that waits for its confirmation will run. Those that were already sent are checked.
### 2. Say who looks at it
Press **I will look at it**, so that two people do not do the same. Then write the reason.
### 3. Choose how it comes back
| Way | When | Who signs |
|---|---|---|
| Change it | The text is wrong. It is [the usual way](change-an-answer.md) | The usual people |
| **Say another text for 24 hours** | Customers need something while you correct it | The owner or Risk |
| **Emergency restore** | The version of before was right | Whoever is on call |
| **Resume as it was** | It was a false alarm | The owner. Risk, if it is an action |
### 4. Somebody else signs
Whoever asks never signs. If you correct it with a draft, whoever signs says whether that version solves it. If it does, the stop ends when it is published.

## Where it can turn off

| What happens | What to do |
|---|---|
| Nobody takes care of it. | After 15<!-- = desk.stopping.LATE --> minutes, the deputies are told too. |
| You put “until a time”. | When it comes you are told. **It does not come back by itself.** |
| The 24 hours of the other text pass. | The chat goes back to the usual text of something stopped. |
| Nobody can sign. | Ask the access administrator. The page says who could. |
| It is not one piece, but everything. | Whoever maintains the server can publish an earlier release, with `load.py --use`. |

The notices are in the console. Nobody gets an email or a telephone call, so tell whoever has to know.

## How it ends

The piece or the action is in use again, or another version has taken its place. The history says who stopped it, for how long and why.

A conversation that was open before a corrected version does not get the wrong text back: there it stays stopped, and a person takes it.

## Time limits

| What | How long |
|---|---|
| To stop it | At once |
| Deputies are told if nobody looks at it | 15<!-- = desk.stopping.LATE --> minutes |
| Another text meanwhile | 24<!-- = desk.stopping.LASTS --> hours |

## For whoever maintains it

- A stop is not in the release. `assistant/stops.py` reads it in every turn, so it reaches the open conversations.
- The model does not get the text of what is stopped, so it cannot say it.
- `desk/stopping.py` says who may stop, ask and sign. For an action, the gate looks at the stop again just before it runs.
