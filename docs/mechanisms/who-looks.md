---
title: Who looks at what happens
summary: How the content says which role looks at each incident, and how to change it.
also: [incident, role, review, department, legal, routing, alert, notification, assign, responsible, inbox]
kinds: [incident, role, review]
code: [desk/reviewing.py]
tests: [tests/test_reviewing.py, tests/test_departments.py]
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
| Department | Which roles its people have | The people of Legal have the role Legal |
| Review | Which roles look at an incident, and where | Risk decides when two documents do not agree |

The people are not in the content. [Access](../screens/access.md) says which department each one belongs to, and which permissions they have. Somebody has a role in one of these ways:

- Their department has it. Then it counts in every department and country.
- They have the permission of the same name, such as Risk and compliance. Then it counts where the permission does.
### A department that attends no customers
Legal or Risk can be a department too. Its card says `only: agent`. Customers never hear of it, no case is passed to it, and it holds no answers for them.

### Which rule counts

1. The review that names the department.
2. The review that names no department.
3. If neither has anybody today, whoever got it before there were reviews.

A country can have its own roles in the same review. If an incident is about several countries, it is for whoever has the role in all of them.
### What cannot be published
- A review that sends an incident to a role that does not resolve it.
- Two reviews for the same incident and department.
- An incident that the program does not find.
- A role that no department has and that is no permission.

### What never changes
Getting an incident gives no permission to sign. Risk signs the reviews, the roles and which roles a department has. If a report says that a reply can do harm now, whoever is on call always gets it.

## An example

A bank wants its reviewer of the country to look at the sentences that lose their proof. Somebody opens that review in Content, adds the role and asks for a signature. Risk signs it. From then on the reviewer has them in **To look at**, with the rule that says why.

In Banco Alisio, two documents say a different number of days for the same hold on a card. The head of Cards does not know which one is right, and asks. The question reaches the people of Legal, because a review says that contradictions about cards are theirs. One of them chooses. The draft gets that value, and it still needs its signatures.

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
- `Person.roles`, in `desk/people.py`, has those that come from the department. `may` never looks at them, except to read.
- `check_departments` and `check_reviews`, in `knowledge/check.py`, refuse what cannot be published.
