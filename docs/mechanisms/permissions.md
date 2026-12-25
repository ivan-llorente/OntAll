---
title: Permissions
summary: How it is decided what each person of the staff may see and do.
also: [roles, rbac, access control, authorisation, deputy, segregation]
code: [desk/people.py, desk/access.py]
tests: [tests/test_people.py, tests/test_access.py]
permissions: [owner, market, risk, quality, actions, care, on_call, supervisor]
---
## In short

There are twelve permissions, and a person can have several. Each one may be limited to some departments, countries, kinds of piece or languages, and to some dates. The server checks them in every call. The page only shows what you may do: hiding a button protects nothing.

## The problem it solves

If one person can write, sign and give permissions, one mistake or one bad day is enough. Here the work is divided, and the server makes sure of it.

## How it works

Everybody who works in the company reads what is published, without asking for it. They do not see drafts, nor how the content is made. For anything else somebody has to give them a permission:

| Permission | What it lets somebody do |
|---|---|
| Head of a department | Write, sign and stop the content of their departments |
| Reviewer of a country | Say and sign what is different there |
| Risk and compliance | Write and sign rules, change the settings |
| Quality | Look at failures and correct tests |
| Owner of the actions | Decide what the chat does by itself |
| Access administrator | Ask for permissions, and load documents |
| Independent control | Read everything and change nothing |
| Human agent | Attend cases |

And four that are added to a person: on call, second signature, reviewer of a language and supervisor.
### What can never be
- Independent control with any other permission.
- Whoever gives access with a permission that signs content.
- Somebody who signs what they wrote. This is looked at in each change.
### Dates and deputies
A permission counts between its dates. A deputy has the same as the person whom they cover, or less, and cannot pass it on.

## An example

Somebody may sign for Portugal. A change of the common text affects every country, so they cannot sign it alone. They can sign the text of Portugal.

## What it does not do

- It does not say who you are. [The company's sign-on](sign-in.md) does.
- Whoever has any permission can also read the drafts and the documents of every department. They are not limited to their own.
- It does not close the reading to somebody from outside the company, nor give them an end date.
- It does not give permissions by itself. [Two people](../processes/give-access.md) take part.

## Where you see it

- In [Access](../screens/access.md), and yours in [Profile](../screens/profile.md).

## For whoever maintains it

- `KEYS` in `desk/people.py` says what each permission allows. `may` answers in a place, and `somewhere` only serves to show a page.
- A permission without a limit counts everywhere. Somebody limited to a country cannot change what has no country.
- `EVERYBODY` in `desk/api.py` has the calls for whoever has no permission. Any other one is refused before it begins, so a new call is closed until it is written there.
- A refusal names whoever gives access today: `people.refused` puts the names. If a page only shows less, `askFor` in `web/lib/desk.ts` says it.
- What an address names and does not exist raises `Missing`, in `desk/errors.py`. The page then says that there is nothing called so, and never speaks of permissions. Whoever may not see that kind of piece is refused before, so they do not learn whether it exists.
- Read them with `people.staff` and `people.may`, never from the table.
