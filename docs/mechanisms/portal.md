---
title: Go to another product
summary: The bar over the header, how you go from this web to Work and Team knowledge, and what you see if one does not answer.
also: [portal, bar, preview, back to, way back, switcher, switch product, home, work, team knowledge, company knowledge, not responding, down]
code: [desk/portal.py, web/lib/back.ts, web/parts/back.tsx, web/app/portal/demand/route.ts, web/frame/portal.tsx, web/frame/frame.tsx, web/lib/door.ts, "web/app/(staff)/go/[product]/page.tsx", "web/app/(staff)/go/[product]/silent.tsx"]
tests: [tests/test_portal.py, web/tests/back.test.ts, web/e2e/web.spec.ts]
variables: [PORTAL_KEY]
---
## In short

OntAll can work alone or be one of the products of a portal. In the portal it is called **Company knowledge**, it begins with [what the company asks](../screens/demands.md), and a bar over the header takes you to the others: **Home**, **Work** and **Team knowledge**. If one of them does not answer, you are told, and the rest goes on.

## The problem it solves

Somebody who works with three products should not have to remember three addresses, or learn three ways of moving. And a fault in one of them should not leave anybody in a broken page, without a way out.

## How it works

1. The bar says in which product you are. It is always in view, also when the page goes down.
2. Press its name and you see the products, always in the same order. The one where you are is marked.
3. Pick another. This web first asks the other one whether it answers. It waits 2 seconds at most.
4. If it answers, you are there. [You are not asked to sign in again](sign-in.md).
5. If it does not, you stay here and read which one it is. **Try again** asks once more.

Opening the list asks nothing of anybody, so it opens at once even if every other product is down.
### Coming from a piece of work, and going back
Whoever reads an epic in Work can look at a demand there, without leaving it. Work asks this web for it at that moment, for that person, and keeps no copy. If they open it whole, here they see **Back to OFE-2** over the title, with the name of the epic.

It stays while they go from one demand to another, and leads to the epic, not to the page before. Whoever picks a product in the bar has changed the subject, so it is not there.
### If this one does not answer
The web and the program in Python are two. If Python does not answer when a page opens, and 10 seconds are enough to say so, the page says that Company knowledge does not respond. The bar is still there to go to the others.

## An example

Marta reads a policy in Company knowledge and wants to see the work that it affects. She presses **Company knowledge** in the bar and picks **Work**. It is being updated and does not answer. She reads “Work isn't responding”, goes back to the policy, and tries again later.

## What it does not do

- It does not know what is happening inside another product, only whether its page answers.
- It does not show which products are down before you pick one.
- It gives the other web one demand at a time, and nothing else: no list, no draft and nothing of the assistant.
- It does not mix pages. Each web draws its own, and loads nothing from the other.
- It does not decide what you may do. That is in [Permissions](permissions.md).

## Where you see it

| What you read | What to do |
|---|---|
| “Work isn't responding” | Try again in a while. What you have open in Company knowledge still works. |
| “Company knowledge isn't responding” | The program in Python does not answer. Whoever maintains it can see why in its log. |

## For whoever maintains it

The bar appears when the web has `WORK_URL`, the address of the other web. Without it, the header is the one of OntAll alone. See the variables in [Sign in and out](sign-in.md).

- The two webs draw the same bar, each with its own code. If you change its order, its names or its colours here, change them in the other one too.
- The other web needs three pages: `/` for Home, `/work` and `/team-knowledge`. A page that sends you to sign in counts as an answer.
- `PORTAL_KEY` lets the other web ask for a demand, in `POST /portal/demand`. It is the same key in the two webs, of 32 bytes at least: the other one calls it `HIVE_COMPANY_KNOWLEDGE_KEY`. Without it, nobody can ask. Give it to the program in Python, and never write it in a file of the repository.
- What comes is signed with that key, says for which person it is and counts for a minute. Python checks it in `desk/portal.py`, and then the permissions of that person.
- The way back is `back` in the address of a demand. Only the address of a piece of the other web is accepted, and the name comes from it (`web/lib/back.ts`). `/go/<product>?to=` leads there, with `returned=1` so that the other web finds the place where they were.
- The links go to `/go/<product>` in this web, and that page sends you on. It only knows those three, so nobody can use it to send people to another site.
- The bar is light and keeps its colours when this web is dark, so that it does not change when you go from one product to another.
