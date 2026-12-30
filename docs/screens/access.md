---
title: Access
summary: Who may do what, until when and who decides, with a review of every permission each six months.
also: [permissions, roles, department, team, deputy, suspend, review, holidays, leaver, administrator]
pages: [access]
calls: [desk/access_list, desk/access_get, desk/access_preview, desk/access_give, desk/access_cover, desk/access_reduce, desk/access_remove, desk/access_resume, desk/access_move, desk/access_suspend, desk/access_answer, desk/access_withdraw, desk/access_begin_review, desk/access_review, desk/access_record]
permissions: [access]
tables: [permission, access_request, access_review, review_item]
jobs: [access]
code: ["web/app/(staff)/access/page.tsx", "web/app/(staff)/access/[person]/page.tsx", "web/app/(staff)/access/shared.tsx", desk/access.py, desk/people.py]
tests: [tests/test_access.py, tests/test_departments.py]
---
## In short

Here permissions are given, reduced and removed. Two people take part: the access administrator asks, and whoever is responsible for that person decides. Suspending somebody is the exception: it is immediate. Every six months all the permissions are reviewed.

## Who can open it

- **The access administrator** sees everybody and asks for the changes.
- **Whoever is responsible for somebody** sees their own people and decides on them.
- **Independent control** reads everything and changes nothing.

Nobody can ask for a permission of their own, or accept it.

## What you see

### Everybody

- <!-- access.solve -->**To solve:** places where nobody can sign, roles that nobody has, and combinations that the system does not allow.
- <!-- access.people -->**People:** their department, what each one can do, where, how many times they have signed in 6 months, who decides on them, their deputy and their state.
- <!-- access.record -->**Record:** who gave what to whom, when and why. **Search** looks for a person, an action or a reason, and **See more** goes further back.

### One person

- **Their department**, and what reaches them because of its roles. Its name leads to its card.
- <!-- access-one.permissions -->Their permissions: what each one lets them do, its dates, who asked for it and accepted it, why, and its use.
- <!-- access-one.ended -->The permissions that ended or were not accepted.
- <!-- access-one.record -->Their record.

## What you can do

### Change what somebody may do

These are for the access administrator. All of them need a reason.

| On the screen | What happens | Can it be undone? |
|---|---|---|
| **Give a permission** <!-- access-one.give --> | Choose what, where and the dates, a year at most. The page says in words what it would let them do. **Ask for it** sends it. | Yes, withdraw it or remove it |
| **Name a deputy** <!-- access-one.deputy --> | Somebody signs in the place of a person who is away, with the same permissions or fewer. It ends by itself on its last day. The access administrator can also ask for one for themselves. | Yes, remove it |
| **Reduce**, **Ask to reduce it** <!-- access-one.reduce --> | Leaves it with fewer departments, countries or days. | With a new permission |
| **Remove**, **Ask to remove it** | Takes it away. | With a new permission |
| **Change their department** | They belong to another one, or to none. What its roles look at reaches them, and they can answer it. It lets them sign nothing. | Yes, change it again |
| **Suspend now** <!-- access-one.suspend --> | They cannot do anything from this moment. Nobody has to accept it. What they signed and is not published yet does not count any more. | Yes, **Let them in again** |
| **Let them in again**, **Use it again** <!-- access-one.again --> | Asks to give back what was suspended. | Yes, suspend again |
| **Withdraw it** | Takes back something that was asked for. | Yes, ask again |

Except suspending, nothing counts until whoever is responsible accepts it.

### Answer a request

| On the screen | What happens | Who may | Can it be undone? |
|---|---|---|---|
| **Accept** <!-- access.requests --> | The change counts from its first day. | Whoever is responsible for that person | With another change |
| **Refuse**, **Refuse it** | Nothing changes. Whoever asked reads why. | The same | They can ask again |
| “When they answered” and “How you received it” <!-- access.outside --> | If whoever decides does not use this page, the administrator notes the day and how they answered. | The access administrator | No |

### Review every permission

| On the screen | What happens | Who may | Can it be undone? |
|---|---|---|---|
| **Begin a review** <!-- access.begin --> | Asks again about every permission. By itself it begins every 6<!-- = desk.access.MONTHS --> months. | The access administrator | No |
| **Keep**, **Reduce**, **Remove** <!-- access.review --> | Choose one for each permission and save it. Nothing is marked beforehand. | Whoever is responsible for that person | With another change |

<!-- access.review-due -->A review lasts 10<!-- = desk.access.DAYS --> working days. A permission that nobody has answered is suspended on the last day.

### For independent control

<!-- access-one.export -->**Export their permissions** saves them in a file with its fingerprint. The export is noted.

## States and messages

| State of a person | What it means |
|---|---|
| Up to date | Nothing waits. |
| Pending | Something about them waits for an answer. |
| A deputy is missing | They are the only one who can sign something, and nobody can do it for them. |
| Suspended | They, or one of their permissions, are suspended. |

| What you read | What to do |
|---|---|
| The system does not allow it <!-- access-one.forbidden --> | Two permissions cannot go together. Independent control goes alone. Whoever gives access does not sign pieces. |
| **Save it anyway** <!-- access-one.sure --> | A change that waits would be left without anybody to sign it. Name somebody first, or go on knowing it. |
| “These are your own permissions.” | Somebody else who gives access has to change them. |
| “Nobody is responsible for them” | Nobody can accept a change. It has to be solved outside this page. |
| It has already been decided | Press **See how it is now**. |

## What happens next

The request goes to the [inbox](inbox.md) of whoever decides. When a permission ends or is taken away, what that person could sign is asked of others, and the page says which changes moved.

## Common questions

### Somebody leaves today. What do I do?

Open their page and press **Suspend now**. After that, ask to remove their permissions with calm.

### What is the difference between a department and a permission?

The department says what reaches somebody. A permission says what they may do. Somebody can answer a contradiction because their department has that role, and sign nothing without a permission.

### Why does the administrator not decide alone?

So that nobody can give power to a friend. One person asks and another one accepts, and both names stay in the record.

### Does “no signature in 6 months” mean that they do not need it?

Not always. It counts the signatures of content and the second signatures. It does not count stops, settings, plans or cases.

### Does the review of every six months ask about departments?

No, only about permissions.

## For whoever maintains it

- `desk/people.py` says what each permission lets somebody do, and which ones cannot go together.
- `desk/access.py` has a task that looks at the clock every 5 minutes. It begins and ends the reviews, and ends what has expired.
- A permission counts only if its state is `active` and today is between its dates. Read them with `people.staff` and `people.may`, never from the table.
- Anything new that waits for a signature has to be added to `_asked_again`, so that it moves to others when somebody leaves.
- The people come from `people.yaml` when the company is loaded. The sign-in is simulated.
