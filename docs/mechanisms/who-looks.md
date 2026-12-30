---
title: Who looks at what happens
summary: How the content says which role looks at each incident, and how to change it.
also: [incident, role, review, routing, alert, notification, assign, responsible, inbox]
kinds: [incident, role, review]
code: [desk/reviewing.py]
tests: [tests/test_reviewing.py]
---
## In short

An incident is something that somebody has to look at, such as two documents that do not agree. The content says which role looks at each one, by department and by country. The inbox reads it from there. Changing it is changing a piece, with its draft and its signature.

## The problem it solves

Each company shares the work in its own way. If the program said who gets each notice, another way of working would need another program.

## How it works

| Piece | What it says | For example |
|---|---|---|
| Incident | What has happened | Two documents do not agree |
| Role | What it resolves | Risk and compliance resolves contradictions |
| Review | Which roles look at an incident, and where | Risk decides when two documents do not agree |

The people are not in the content. Each one has their roles in [Access](../screens/access.md).

### Which rule counts

1. The review that names the department.
2. The review that names no department.
3. If neither has anybody today, whoever got it before there were reviews.

A country can have its own roles in the same review. If an incident is about several countries, it is for whoever has the role in all of them.
### What cannot be published
- A review that sends an incident to a role that does not resolve it.
- Two reviews for the same incident and department.
- An incident that the program does not find.

### What never changes
Getting an incident gives no permission to sign. If a report says that a reply can do harm now, whoever is on call always gets it.

## An example

A bank wants its reviewer of the country to look at the sentences that lose their proof. Somebody opens that review in Content, adds the role and asks for a signature. Risk signs it. From then on the reviewer has them in **To look at**, with the rule that says why.

## What it does not do

- It covers three incidents: a contradiction, a report of a wrong reply and a sentence without its proof. The rest of the inbox still has its own rules.
- It sends no email. The notice waits in the inbox.
- Customers and their assistant never get these pieces.

## Where you see it

- In [Content](../screens/content.md), under **Reviews**, **Roles** and **Incidents**.
- In [Inbox](../screens/inbox.md), each notice says why you get it.

## For whoever maintains it

- `desk/reviewing.py` has the rules, without a database.
- `incidents` and `reviewers`, in `knowledge/model.yaml`, say what the program finds and which permissions may look at it.
- A new incident needs the code that finds it, its line in `incidents`, and `Reviewing.of` where its rows are made.
- `check_reviews`, in `knowledge/check.py`, refuses what cannot be published.
