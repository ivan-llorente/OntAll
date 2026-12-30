---
title: Give, cover and suspend access
summary: How somebody gets a permission, who covers them when they are away and how access is taken away at once.
also: [permission, new person, deputy, holidays, leaver, suspend, onboarding]
code: [desk/access.py, desk/people.py, "web/app/(staff)/access/page.tsx", "web/app/(staff)/access/[person]/page.tsx", "web/app/(staff)/access/shared.tsx"]
tests: [tests/test_access.py, tests/test_people.py]
tables: [person]
---
## In short

The access administrator asks for a permission, and whoever is responsible for that person accepts it. That way nobody gives power alone. To cover somebody who is away, a deputy is named. Suspending somebody needs only one person and takes effect at once.

## When it begins

Somebody new arrives, changes their work, goes on holiday or leaves.

## The way

| Step | Who | Where | Do customers notice? |
|---|---|---|---|
| 1. Ask for it | The access administrator | The page of the person, in Access | No |
| 2. Accept it | Whoever is responsible for that person | Access, or their inbox | No |

## Step by step

### Give a permission
1. In [Access](../screens/access.md), open the person and press **Give a permission**.
2. Choose what, where and until when. The page says in words what it would let them do.
3. Write the reason and press **Ask for it**.
4. Whoever is responsible accepts. It counts from its first day.

If the responsible does not use the console, the administrator notes the day and how they answered.
### Say which department they belong to
Press **Change their department**, choose it and write the reason. The page says what will reach them because of its roles. It has to be accepted too.
### Cover somebody who is away
Press **Name a deputy**, and choose the days. The deputy has the same permissions or fewer, and they end by themselves. The deputy does not sign what they wrote either.
### Suspend somebody at once
Press **Suspend now**. They cannot do anything from that moment. What they signed and is not published yet does not count any more, and it is asked of others. Then ask to remove their permissions.
### Reduce or remove
**Reduce** leaves fewer departments, countries or days. **Remove** takes it away. Both have to be accepted.

## Where it can turn off

| What happens | What to do |
|---|---|
| “The system does not allow it” | Two permissions cannot go together. Whoever gives access signs no content, and independent control does nothing else. |
| A change that waits would have nobody to sign it. | Name somebody first, or go on knowing it. |
| It is your own permission. | Somebody else has to do it. |
| They are the last person who gives access. | They cannot be removed. Give it to another person first. |

## How it ends

The person can do what was asked for, and nothing else. The record says who asked for it, who accepted it, when and why.

## Time limits

| What | How long |
|---|---|
| A permission | A year at most. It can be given again |
| A deputy | The days that were chosen |
| To accept | No limit |
| To suspend | At once |

## For whoever maintains it

- `KEYS` in `desk/people.py` has the twelve permissions and what each one allows. It also says which ones cannot go together.
- Permissions are read with `people.may`, which looks at the state and at the dates. The server asks it in each call.
- The first people come from `people.yaml`. The sign-in is simulated: in a real company, it would come from its directory.
