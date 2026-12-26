---
title: Home
summary: The two products of OntAll, what they share, what waits for you, and the header.
also: [start, header, menu, sign in, sign out, choose a person, role, department, staff, company, permissions, portal, products, switch product, install, first time]
pages: [home]
calls: [desk/portal, desk/screen, desk/sign_in, desk/companies, info]
code: ["web/app/(staff)/page.tsx", web/parts/product.tsx, web/frame/switcher.tsx, web/frame/frame.tsx, web/frame/who.tsx, web/frame/screen.tsx, web/lib/server.ts, desk/portal.py, desk/api.py, desk/people.py]
tests: [tests/test_flows.py, tests/test_web.py, tests/test_people.py]
---
## In short

OntAll is a portal with two products. **OntAll Assistant** answers customers and acts for them. **OntAll Flows** carries the processes of operations to their end. The home page explains both, and what they share. This page also explains the header, which is the same everywhere.

## Who can open it

Everybody, also without having chosen a person. It shows only a rule that customers are told, names and plain counts. The links to other pages appear only if the person chosen may open them.

## What you see

### The header

- <!-- frame.brand -->The symbol of **OntAll**, which brings you here. It is two things and the relation between them, which is what a knowledge graph is made of.
- <!-- frame.product -->**The product** where you are. Press it to go to **Home**, to the other product or to what is **Shared by both**. A product that you may not open is there, without a link.
- <!-- frame.menu -->The menu of the product. The assistant has **Test bench**, **Cases**, **Content**, **Review** and **Quality**. Flows has **Flow cases** and **Processes**. **Rules** and **How it works** are of both, and there you stay in the product from which you came. You see only what your person may open. A group with several pages shows them at the side.
- <!-- frame.company -->**Company**. It is hidden if there is only one. When you change it, you stay in the same section.
- <!-- frame.person -->**Staff (simulated sign-in)**. You choose who you are, in two steps: first the department and then the person. It is remembered for each company in your browser. [How to find somebody](#how-do-i-find-the-person-that-i-need) says what is in each group.
- <!-- frame.profile-link -->**Profile**, once you have chosen a person.
- **Help**, which opens the documentation of the screen where you are.

<!-- frame.menu-narrow -->On a narrow screen the menu folds behind the button **Menu**. The Escape key closes it.

### The two products

- <!-- home.one-rule -->**One rule, followed in both**: a rule that an action of the assistant and a step of a flow both follow, with what each country says. If the company has no flows, it is an example of another one that has.
- <!-- home.waiting -->**What waits for you**: how much waits for the person chosen, in the two products. It only counts what they may open.
- <!-- home.products -->**Two products, for two kinds of work**: the same six questions, answered by each one, and the way into it.
- <!-- home.shared -->**What they share**: the ontology, the rules, the people and [the gate](../mechanisms/gate.md), with how much there is of each.

## What you can do

| On the screen | What happens | Who may | Can it be undone? |
|---|---|---|---|
| **Staff (simulated sign-in)**, and a department <!-- frame.person-department --> | Shows the people of that department. You are still who you were. | Everybody | Nothing changes |
| **Open OntAll Assistant**, **Open OntAll Flows** <!-- home.open --> | Opens the front of that product. | Everybody. The flows ask who you are | Nothing changes |
| **Talk to it** <!-- home.talk -->, **See the processes** | Opens the [test bench](bench.md), or the [processes](processes.md). | Everybody. The processes ask who you are | Nothing changes |
| A country | Shows what the rule says there. | Everybody | Nothing changes |
| A person of the list | You are that person at once, and the page opens again for them. | Everybody | Choose another one |
| **Sign out** <!-- frame.sign-out --> | You are nobody again: **Nobody yet**. | Whoever has chosen a person | Choose a person again |

## States and messages

| What you read | What to do |
|---|---|
| **Nothing is loaded yet** <!-- home.nothing-loaded --> | Run one of the two commands of the page and press **Look again**. |
| **Who are you?** <!-- frame.who-page --> | The page depends on what each person may do. Press **Choose** and pick somebody. |
| “You do not have permission to see this.” <!-- frame.not-allowed --> | Choose another person, or ask whoever administers access for the permission. |
| “Your access is not active” <!-- frame.inactive --> | The person is suspended. Somebody has to give the access back. |
| **There is no such company**, **Nothing is loaded** <!-- frame.no-company --> | Choose another company in the header, or load one. |
| **There is no such page** <!-- frame.no-page --> | The address is wrong. Pick a page in the header. |
| **Nobody works here yet** <!-- frame.nobody --> | The company has no staff. The page says how to add it. |
| “The server does not answer” <!-- frame.server-down --> | The program in Python is not running. Start it with `uv run python server.py` and press **Try again**. |
| “See how it is now” <!-- frame.changed --> | Somebody changed the same thing before you. Look at it again before you decide. |

## What happens next

To see what the assistant says, go to [OntAll Assistant](assistant.md). To see how a process goes on, open [Flow cases](flows.md).

## Common questions

### How do I find the person that I need?

Open **Staff (simulated sign-in)** and choose where to look. The figure beside each group is how many people it has.

| Group | Who is there |
|---|---|
| Each department | Those with a permission for that department. Below, those who work in every department. |
| **Every department** | Heads, human agents and supervisors without a department of their own. |
| **Countries** | Those who review the content of a country. |
| **Risk and compliance** | Those who sign policies, actions and settings. |
| **Quality, control and support** | Everybody else, such as quality, audit, access and on call. |
| **Everyone, by name** | All the staff, also those with no permissions now. |

- Somebody who does several jobs is in several groups. Under each name you read what they do there.
- <!-- frame.person-recent -->**Recent** has the last 3 people that you were, to go back to one of them quickly.
- <!-- frame.person-few -->A company with 8 people or fewer has no groups: you see everybody.
- The Escape key, or a click outside, closes the list and changes nothing.

### Is the sign-in real?

No. You choose a person from a list, without a password. The permissions of that person are real: the server checks each one.

### Can I send somebody the address of a page?

Yes, to somebody who uses the same computer. <!-- frame.address -->The address carries the company and the filters. <!-- frame.back -->Going back leaves you where you were on the page. <!-- frame.old-addresses -->The addresses of earlier versions lead to the new ones.

### Why can nobody else on the network open it?

<!-- frame.local-only -->The two programs answer only on the computer where it runs. There is no real sign-in yet, so it must stay like that.

## For whoever maintains it

- `web/frame/frame.tsx` paints the header and the side, and knows the company and the person. `web/frame/screen.tsx` asks whether the page may be opened and shows it. [Add a page](../guides/page.md) says how one is made.
- `web/lib/server.ts` is the only place from which the web calls the program in Python. It refuses what was not asked for with an address of this computer.
- `web/frame/who.tsx` paints the list of people. Its groups come from `groups()` in `desk/people.py`, which looks only at the permissions of today. A new kind of permission without a department goes to the last group, unless `GROUP` says another one.
- `MENU` and `INSIDE` in `desk/api.py` say which pages there are, and which permission each one needs.
- <!-- frame.size -->`server.py` refuses a request of more than 20 MB.
- <!-- frame.announce -->What changes without a new page is also said to screen readers, through `desk.say`. <!-- frame.skip -->The first link of each page jumps to the content.
- `desk/portal.py` has what the home page says. It is open to everybody, so only names, counts and a rule that customers are told leave there.
- `PRODUCT` in `desk/api.py` says of which product each group of the menu is. What is not there is of both.
