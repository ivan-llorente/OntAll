---
title: How a service feeds OntAll
summary: How the artifacts of a backend service become cards, and how each product only sees what is for it.
also: [sdlc, artifacts, boundaries, products, knowledge limits, leak, contract, provenance, drift]
code: [backends/contract.py, backends/proposing.py, backends/comparing.py, backends/store.py, knowledge/check.py, migrations/0045.backends.sql]
tests: [tests/test_backends.py, tests/test_backends_of_the_bank.py]
---
## In short

A service already describes its part of the company while it is built. Code turns that into cards, without a model, and says where each one comes from. People add what the service cannot know, open each card to a product and sign. A product never gets what is not for it.

## The problem it solves

The rules of a service and those of OntAll are about the same things. If somebody copies them by hand, they stop agreeing with the first change. If everything is copied, the assistant of customers knows the insides of the service.

## How it works

### From each artifact to a card

| What the service publishes | What comes out |
|---|---|
| Glossary | The concept, and how customers call it |
| States and commands of the domain | The steps of a flow, with what each one needs and leaves |
| Invariants, and the messages of their errors | Rules that the gate checks |
| API | Which operation does each step |
| Events | What each step leaves done, in words |
| “What customers are told”, in the PRD | Answers for customers |
| Decisions | Why, as a source. Never a rule |

A service knows what can be done, but not who decides it, nor when. That is asked. The end that is farthest from the beginning is taken as the reason of the service, and the others as ways out.

### Which product sees each card

1. A card that comes from a service is closed. In `products` it says which products may see it.
2. The filter is in code, before anything is written for the assistants to read. The model never gets the rest.
3. A card that names a closed one goes without that name.
4. A closed rule still decides. The assistant only says that it cannot be done from the chat.
5. An answer for customers with a technical word of the service cannot be signed.
6. If the company orders its answers by topic, those of the service get a topic of their own. It only says what the concept is.

This is added to what each person may see. Both are needed.

### When the service changes

The signed cards are a copy, so a new version changes none. It is compared with the signed one, and each change says which cards it touches. A step that uses an operation that is gone stops its case, and nothing is noted as done.

## An example

It is of a small shop that is only in the tests of the program, in `tests/knowledge/`. Its service sends a new unit of a faulty item.

- Version 1.0 replaces items of up to 300 €. Its flow has seven steps, and nobody wrote their order.
- Version 1.1 goes down to 150 €, gives another name to an operation and can answer that there will be a unit soon.
- One step breaks, one rule no longer agrees and there is a new question. A field that also changed touches nothing.
- The PRD of 1.1 still tells customers 300. That answer cannot be open to the assistant until the team corrects it.

### The one that you can open

Banco Alisio, the invented bank, has a service that allows one card payment above the daily limit. Its figures are an example too.

- Version 1.0 accepts payments of up to 2,000 €, and version 1.1 of up to 1,000 €. It also gives another name to an operation.
- The step **Prepare the extra limit** breaks. A case that was open stops there, and it goes on when somebody signs the cards of 1.1.
- The rule of 2,000 € no longer agrees, and neither does what the PRD tells customers.
- A payment of 1,400 € got through before. Now its case stops with the reason, because nobody has written what is done then.

## What it does not do

- It is a simulation. The services are invented, and the examples of their API answer for them. They never refuse anything.
- It compares a version with the cards that came from the service. A rule that somebody wrote by hand with the same figure is not found.
- An answer that no longer makes sense is not pointed out, such as a signature above a figure that the service no longer accepts.
- What is open to OntAll Assistant is shown, not published. It would need the signatures of any other content.
- It reads artifacts with this form. Those of another team would need a reader of their own.
- The cards that people wrote before there were products say nothing of them, and all the products see them.
- A technical word is only found if the service writes it down as one.
- It understands one aggregate for each service, and rules of a single condition.

## Where you see it

In [Backend services](../screens/backends.md).

## For whoever maintains it

- `Contract` in `backends/contract.py` is the only one that knows the files. Another form of artifacts only changes that one.
- `pieces` and `questions` in `backends/proposing.py` make the cards. They name no service: a test looks for that.
- `changes` in `backends/comparing.py` says what a version touches. A figure is the same with or without a mark for the thousands.
- `for_product` in `knowledge/check.py` is the filter. `for_assistant` and `flows/cards.py` use it.
- The flows take the signed cards from `signed` in `backends/store.py`, and what the services answer, from `running`.
