---
title: The shift
summary: For the supervisor, the open cases by the time they have left, and what only a supervisor decides.
also: [supervisor, assign, reassign, exception, authorise, team, workload, gaps]
pages: [shift]
calls: [desk/shift_get, desk/shift_people, desk/shift_assign, desk/exception_decide]
permissions: [supervisor]
tables: [exception_request]
code: ["web/app/(staff)/shift/page.tsx", desk/shift.py, desk/excepting.py, assistant/exceptions.py, assistant/deadlines.py]
tests: [tests/test_shift.py]
---
## In short

The shift shows a supervisor which case will be late first, whose turn it is and what waits for their decision. From here you give a case to somebody and answer the exceptions that human agents ask for.

## Who can open it

- Supervisors, for their teams and countries.
- Quality, but only for the last part: signatures that are too quick.

## What you see

<!-- shift.now -->The title sums up how things are now. The page is read again every 15 seconds.

### The cases

<!-- shift.cases -->They go by the time that they have left. Each one says:

| Column | What it says |
|---|---|
| **Customer** | Who it is, with the number, the team and the country. |
| **What they need** | A sentence. It says if the AI summed it up. |
| **Language** | In bold if nobody of the team speaks it. |
| **Whose turn it is** | The customer, the human agent, you, or nobody yet. Red if it is blocked. |
| **Due** | The time promised. Red if it has passed. |

### It needs your decision

<!-- shift.exceptions -->Each card is an exception that a human agent asks for. It has the reason, which rule says no, what code has checked, what will change and the most that you can authorise.

### Gaps today

<!-- shift.gaps -->Languages of open cases that nobody of the team speaks. The customer may choose another language or an automatic translation. A complaint needs a person who speaks it.

### Signatures that are too quick

<!-- shift.quick -->Somebody has authorised almost everything in a few seconds this week. It takes at least 10 decisions to appear here. It links some of them, so that you can read them again. It accuses nobody.

## What you can do

| On the screen | What happens | Who may | Can it be undone? |
|---|---|---|---|
| **Assign**, **Reassign** <!-- shift.assign --> | Shows who can have the case, how many they have and whether they speak the language. | Supervisors | Yes, reassign it |
| **Give it to** a person | The case is theirs. Whoever had it is told. <!-- shift.kept-text -->What was being written to the customer goes with the case. | Supervisors | Yes, reassign it |
| **Take it myself** | The case is yours. | Supervisors who are also human agents of that team | Yes, reassign it |
| **Authorise** <!-- shift.decide --> | The human agent may do exactly that, once and during one hour. Customers notice it when it is done. | A supervisor who did not ask for it | No. It ends by itself |
| **Refuse** | The rule stands. The human agent reads your note. | The same | They can ask again |
| **Ask for another amount**, **Ask for it** | You propose another figure. The human agent has to ask for it again. | The same, if it has an amount | Yes, they may not ask for it |

## States and messages

| What you read | What to do |
|---|---|
| **This is not up to date.** | The server did not answer. It tries again by itself. |
| **You asked for it, so somebody else has to decide.** | Nobody authorises their own request. |
| **There is nobody else who can have it.** | Nobody else works in that team and country. |

## What happens next

An authorised exception does not run by itself. The human agent prepares the change in [Cases](cases.md), and the gate checks everything else again. If the hour passes, they have to ask again.

## Common questions

### Can I authorise anything?

No. Only policies that admit exceptions, and only up to their limit. Everything else of [the gate](../mechanisms/gate.md) still counts.

### Can I see the cases of other teams?

No. Only those of the teams and countries of your permission.

## For whoever maintains it

- `desk/shift.py` works out the order each time. Nothing about it is saved.
- `assistant/deadlines.py` works out the hours that are left, with the timetable and the holidays of each country.
- `QUICK` in `desk/excepting.py` has what counts as too quick: decisions, share and seconds.
- An exception lasts 1<!-- = assistant.exceptions.LASTS --> hour, for one action, one thing and some exact values.
- A card in which somebody is writing is not painted again.
