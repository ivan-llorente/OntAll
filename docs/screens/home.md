---
title: Home
summary: What the product does, how much there is in each part, and the way to every page.
also: [start, header, menu, sign in, sign out, choose a person, role, department, staff, company, permissions, vendors, install, first time]
pages: [home]
calls: [desk/overview, desk/screen, desk/sign_in, desk/companies, info]
code: ["web/app/(staff)/page.tsx", web/frame/frame.tsx, web/frame/who.tsx, web/frame/screen.tsx, web/lib/server.ts, desk/overview.py, desk/api.py, desk/people.py]
tests: [tests/test_overview.py, tests/test_web.py, tests/test_people.py]
---
## In short

The home page says what OntAll is for: assistants built on your ontology and knowledge graph, with customer support as the first use. It explains it with a real published answer and shows how much there is in each part. This page also explains the header, which is the same everywhere: the company, the person and the menu.

## Who can open it

Everybody, also without having chosen a person. It shows only what customers can read and plain counts. The links to other pages appear only if the person chosen may open them.

## What you see

### The header

- <!-- frame.brand -->**OntAll**, the name of the product, which brings you here. Its symbol is two things and the relation between them, which is what a knowledge graph is made of. On a window of medium width only the symbol is left.
- <!-- frame.menu -->The menu: **Test bench**, **Cases**, **Content**, **Review**, **Quality**, **Rules** and **How it works**. You see only what your person may open. A group with several pages shows them at the side.
- <!-- frame.company -->**Company**. It is hidden if there is only one. When you change it, you stay in the same section.
- <!-- frame.person -->**Staff (simulated sign-in)**. You choose who you are, in two steps: first the department and then the person. It is remembered for each company in your browser. [How to find somebody](#how-do-i-find-the-person-that-i-need) says what is in each group.
- <!-- frame.profile-link -->**Profile**, once you have chosen a person.
- **Help**, which opens the documentation of the screen where you are.

<!-- frame.menu-narrow -->On a narrow screen the menu folds behind the button **Menu**. The Escape key closes it.

### One question, the answer of each country

- <!-- home.example-question -->Up to 3<!-- = desk.overview.EXAMPLES --> published questions, each of a different department. None of them is stopped now.
- <!-- home.example-country -->The same question with the answer of each country.
- <!-- home.example-changes -->When you change country, the words that are different are marked for a moment.
- <!-- home.example-steps -->Who does each step: the model, the code or a person.
- <!-- home.example-reviewed -->When a person last reviewed it. It is the published text, not a reply of the model.

### From a document to an answer

Four steps with what there is now in each one:

| Step | What it counts |
|---|---|
| Bring what you know <!-- home.step-documents --> | Documents, and those that wait for a weight. |
| Turn it into signed content <!-- home.step-content --> | Articles, topics, and drafts to sign or still open. |
| Answer customers <!-- home.step-talks --> | Conversations of customers and open cases. |
| Find what fails <!-- home.step-tests --> | Tests, and how many passed the last time. |

<!-- home.step-links -->Under each step are the pages where that work is done, if you may open them.

<!-- home.rules -->**Your rules hold at every step** says how many rules and actions there are, with links to change them.

### Use the vendor you prefer

<!-- home.vendors -->Which model answers now, and what to set in the server to use another vendor. Your content, rules and tests are the same with any of them.

## What you can do

| On the screen | What happens | Who may | Can it be undone? |
|---|---|---|---|
| **Talk to it as a customer** <!-- home.try --> | Opens the [test bench](bench.md). | Everybody | Nothing changes |
| **See how it works** <!-- home.how --> | Opens this documentation. | Everybody | Nothing changes |
| **Staff (simulated sign-in)**, and a department <!-- frame.person-department --> | Shows the people of that department. You are still who you were. | Everybody | Nothing changes |
| A person of the list | You are that person at once, and the page opens again for them. | Everybody | Choose another one |
| **Sign out** <!-- frame.sign-out --> | You are nobody again: **Nobody yet**. | Whoever has chosen a person | Choose a person again |
| A question or a country | Shows that published answer. It calls no model. | Everybody | Nothing changes |
| A vendor, and **Copy** | Copies the line to run where the server is. | Everybody | Nothing changes |
| **Try it with your own documents** <!-- home.bring --> | Gives the command that reads your folder. Running it calls the model and costs money. | Everybody sees it. It is run in a terminal | Everything stays in drafts until somebody signs |

## States and messages

| What you read | What to do |
|---|---|
| **Nothing is loaded yet** <!-- home.nothing-loaded --> | Run one of the two commands of the page and press **Look again**. |
| **Customers get no answers yet** <!-- home.no-answers --> | Nothing is published. Sign what is in drafts, or write the first article. |
| “Pick one, set it in the terminal of the server and start it again” <!-- home.no-key --> | There is no key of a model, so nobody can chat. The other pages already work. |
| **Who are you?** <!-- frame.who-page --> | The page depends on what each person may do. Press **Choose** and pick somebody. |
| “You do not have permission to see this.” <!-- frame.not-allowed --> | Choose another person, or ask whoever administers access for the permission. |
| “Your access is not active” <!-- frame.inactive --> | The person is suspended. Somebody has to give the access back. |
| **There is no such company**, **Nothing is loaded** <!-- frame.no-company --> | Choose another company in the header, or load one. |
| **There is no such page** <!-- frame.no-page --> | The address is wrong. Pick a page in the header. |
| **Nobody works here yet** <!-- frame.nobody --> | The company has no staff. The page says how to add it. |
| “The server does not answer” <!-- frame.server-down --> | The program in Python is not running. Start it with `uv run python server.py` and press **Try again**. |
| “See how it is now” <!-- frame.changed --> | Somebody changed the same thing before you. Look at it again before you decide. |

## What happens next

From here the usual way is the [test bench](bench.md) to see an answer, and the [inbox](inbox.md) to see what waits for you.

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
- `COUNTS` in `desk/overview.py` has every count of the page. An answer longer than 180<!-- = desk.overview.SHORT --> characters is not an example.
- The vendors of `web/app/(staff)/page.tsx` follow those of `assistant/providers.py`. A test compares them.
