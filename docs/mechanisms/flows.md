---
title: How a flow goes on
summary: How a process of operations comes out of the cards, and who the customer is in it.
also: [workflow, orchestration, planner, goal, steps, identity, proof, idempotent, agent]
code: [flows/planning.py, flows/running.py, flows/cards.py, flows/reading.py, flows/store.py, flows/systems.py, flows/asking.py, flows/seeding.py, knowledge/flows.yaml, desk/flows.py, migrations/0044.flows.sql]
tests: [tests/test_flows.py, tests/test_flows_of_the_bank.py, tests/test_flows_changed_phone.py]
---
## In short

Nobody draws a flow. Its cards say its goal, and what each step needs and leaves. The program finds the shortest way to the goal, does the first step that the gate allows and works it out again. The model only reads texts.

## The problem it solves

The processes of operations live in spreadsheets, emails and the heads of a few people. Drawing each one as a diagram copies the same rules again and again, and the copies stop agreeing. Here a rule is one card. The assistant and every flow follow it.

## How it works

### The cards

They are in the folder `flows` of the company:

- **A concept with a goal** is a flow. It says who may start it, what they have to say, what it is about and when it has ended.
- **An action** is a step. It has conditions and rules, as in the assistant. It also says which system does it and what the case knows afterwards.

### Each step

1. From what is known now, the program looks for the shortest way to the goal.
2. It asks [the gate](gate.md) about the first step, for the program and for each person of the team.
3. If the program may do it, it does it. If only a person may, it waits for them.
4. It writes down what happened and begins again.

If no way leads to the goal, the case stops and says which rule stops it. Before that, it does the steps whose card says `anyway: true`, and what they need. They protect somebody, such as blocking a card.

### Who the customer is

| How it begins | What is known of them |
|---|---|
| Somebody of the team starts it for them | The team vouches for them |
| An email arrives | Who they say they are, and nothing more |
| It is its day | There is no customer |

Each step says what proof it needs, in `proof`:

| In the card | When the customer has to prove who they are |
|---|---|
| Nothing | Only if nobody of the team vouches for them |
| `false` | Never |
| `true` | Always |
| A condition | When it holds, such as an amount of more than 100 |

It can be different in each country, in `by_market`, as with the second signature. The code goes to the contact that the company already had, never to one that came in the message. If nobody knows who the customer is and the next step speaks to them, the case stops until somebody of the team says it.

### When it asks somebody

A step can ask somebody outside, and says how many days it waits and what happens if nobody answers. If what they say matters, the card also lists the `answers`, such as “it was me” and “it was not me”. Each answer can lead to other steps.

### Where the cards come from

Most are in the folder of the company. A backend service can also bring its own: [How a service feeds OntAll](backends.md).

### What is never done twice

Each request to a system carries a key, made of the case and the step. If a system does not answer and it is tried again, the key is the same, so it does not pay twice.

## An example

### In a small shop

This shop is only in the tests of the program, in `tests/knowledge/`. It proves that the same code carries processes that have nothing to do with a bank.

- **Refund for a faulty item.** Somebody of the team starts it. Above 50 € it asks for a photo. A person decides if it is faulty. The program pays up to 50 €, and above that a person who did not register it. From more than 100 € the customer proves who they are, and from more than 200 € somebody else signs.
- **New account for refunds.** An email arrives. The model finds the account in it. The customer proves who they are, always, and the bank says whose account it is.
- **Monthly invoice of the carrier.** It has no customer. The model reads the total, the code compares it with the parcels, and a person pays. More than 1,000 € needs a second signature.

The refund follows the same rule of days as the returns of the assistant: 30 in Spain and 60 in Portugal.

### In the invented bank, Banco Alisio

**Charge that the customer does not recognise.** Somebody of the team of Cards starts it, with the customer on the telephone. The figures and the steps are invented: they are not what the law says.

1. The program finds the real name of the shop, and the person asks the customer again. If they remember it, the case ends there.
2. If not, the program blocks the card. A subscription does not block it, because nobody else has the card.
3. If the PIN was used, a person looks into it first.
4. The program gives back up to 50 €. Above that, a person who did not register the case does it. From more than 100 € the customer proves who they are, and from more than 500 € somebody else signs.
5. The program claims the money from the bank of the shop. After 30 days without an answer, it is the customer's for good. If the shop proves that they bought it, one person takes it back and another one signs.

An open fraud alert stops the money with the same rule that stops the assistant. So does the time to dispute a charge: 120 days, and 180 in Germany. The card is blocked all the same.

**Account blocked because it may be fraud.** Somebody of the team of Cards sees something strange. The steps are invented too.

1. A person looks at the last payments. If they are normal, it ends there.
2. If not, the program blocks the account at once, and a person calls the customer.
3. If it was them, they prove who they are and the program unblocks it.
4. If it was not, a person moves the money to a new account. From more than 1,000 € somebody else signs. Then the program closes the old one.

It has gaps on purpose, as when somebody tells how they work. Nobody has written what is done if the customer does not answer, or has died. Nor if the account was already blocked, or has a payment on hold. [Processes](../screens/processes.md) finds the four.

**New phone for the codes.** Somebody writes to get the codes of the customer on another number. The steps are invented too.

1. The model reads the new number in the message. Whatever else the message says changes nothing.
2. The program asks the customer in the app, where they were already signed in, and waits 2 days.
3. If it was them, a code goes to the old number. With the right code, the program changes it.
4. If it was not them, the program opens a fraud alert at once. A person goes over the last payments with them, and the phone stays as it was.
5. If nobody answers, nothing changes and the case stops. What is done when the old phone is lost is not written, so Processes shows it as a question.

The alert and the number are changed in the customer of the simulation, which is the one that the assistant reads. So an alert that a flow opens also stops the sensitive changes in the chat, and the next code goes to the new number.

## What it does not do

- It is a simulation. The systems are invented, and no real email arrives.
- The cards of the flows are read from their files. They are not signed in the console yet, nor in a release. An emergency stop does not reach them.
- Nothing wakes a case by itself. The days that pass are looked at when somebody opens the list.
- Without the key of a model, a simple pattern reads the texts. No test has read an email with a real model.
- A case only moves if some way leads to its goal. If a rule closes every way, only the steps with `anyway` are done, and somebody has to decide the rest.
- The flow of the bank does not begin from the chat. The assistant opens a dispute by itself, and neither of them knows about the other.
- The answers to the questions for operations are written in the files of the cards. The console has no place for them yet.
- Nothing warns the customer at the old number once it has changed, and an alert that a flow opens is not closed by a flow.
- What nobody has written is skipped. [Processes](../screens/processes.md) shows the steps so that somebody can see what is missing.

## Where you see it

- In [Flow cases](../screens/flows.md), each case with its way.
- In [Processes](../screens/processes.md), the steps and the questions for operations.

## For whoever maintains it

- `Planner` in `flows/planning.py` finds the way. It names no process: a test looks for that.
- `Runner` in `flows/running.py` does the steps. Before each one it asks the gate again, also about whoever asked for a signature that comes later.
- `knowledge/flows.yaml` says which fields the cards of the flows add to those of `model.yaml`. `problems` in `flows/cards.py` checks them before anything runs.
- A real system goes in the place of `flows/systems.py`, with the same call.
- `flows/seeding.py` adds the staff, the orders and the charges of the simulation each time that `load.py` runs. Whoever already uses the console only gets what a rule of the flows reads of them, such as their limit. The customers of the bank get a telephone.
- `LEAVES` in `flows/systems.py` says which operations change the customer.
