---
title: Profile
summary: What you may do, and your last activity.
also: [permissions, me, who am i, role, record]
pages: [profile]
calls: [desk/home, desk/me]
code: ["web/app/(staff)/profile/page.tsx"]
tests: [tests/test_people.py]
---
## In short

Your profile says in plain words what you may do, where and until when. Below it are the last things that you did, or that somebody did to your permissions. Nothing can be changed here.

## Who can open it

Everybody, once they have chosen who they are in the header. Each person only sees their own.

## What you see

- Your name and what you are in the company.
- **What you can do** <!-- profile.can -->: one line for each permission. It says the departments, countries, languages and kinds of piece that it covers. If it ends, it says when.
- **Your last activity** <!-- profile.record -->: the last ten things in the record about you, with who did them and when.

## What you can do

Nothing changes here. To ask for another permission, talk to whoever gives access.

## States and messages

| What you read | What it means |
|---|---|
| **You have no permissions now.** | You can open the web, but not work in it. Ask the access administrator. |
| **Nothing yet.** | You have not done anything that is noted. |

## What happens next

What you may do decides which pages appear in the menu.

## Common questions

### Why do I not see a page that a colleague sees?

Because your permissions do not open it. Compare **What you can do** with **Who can open it** in the documentation of that page.

### Who changes my permissions?

Whoever gives access proposes it, and whoever is responsible for you accepts it. You cannot do it yourself.

## For whoever maintains it

- The sentences are written by `desk/people.py`, from the permissions of the database.
- The sign-in is simulated: a list in the header, with no password. A real one is not built.
