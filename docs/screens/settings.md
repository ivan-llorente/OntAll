---
title: Settings
summary: The rules that the system works with, such as how many people sign, and how to change them without a program.
also: [configuration, preferences, how many signatures, retention, months, repetitions]
pages: [settings]
calls: [desk/settings_get, desk/setting_preview, desk/setting_ask, desk/setting_decide, desk/setting_withdraw]
settings: [review.high, review.medium, review.when_expired, signatures.policy, unsourced_figure, tests.repeat_check]
tables: [setting_request, setting_change]
code: ["web/app/(staff)/settings/page.tsx", desk/settings.py, assistant/settings.py]
tests: [tests/test_settings.py, tests/test_settings_page.py]
---
## In short

Here are the rules that each company can choose: how many people sign, how often a test is repeated or how long data is kept. A change is asked for with a reason, and another person signs it. It counts from that moment on.

## Who can open it

Everybody of the staff can read them. Only Risk and compliance asks for changes. Another person of Risk signs them. If there is nobody else in Risk, an owner signs.

## What you see

Each setting has its choices, and the one that counts now is marked. <!-- settings.starts -->Below, it says at which value it starts. “Not used yet” means that nothing reads it for now.

### Signatures

<!-- settings.signatures -->How many people sign each kind of change.

| Setting | Starts at | Choices |
|---|---|---|
| Low risk change | 1<!-- = settings.signatures.content.low --> | 1, 2 or 3 |
| Medium risk change | 1<!-- = settings.signatures.content.medium --> | 1, 2 or 3 |
| High risk change | 1<!-- = settings.signatures.content.high --> | 1, 2 or 3 |
| A country's own answer | 1<!-- = settings.signatures.country --> | 1, 2 or 3 |
| Policies and actions | 1<!-- = settings.signatures.policy --> | 1, 2 or 3 |
| What the chat does by itself | 1<!-- = settings.signatures.autonomy --> | 1, 2 or 3 |

### Tests

<!-- settings.tests -->

| Setting | Starts at | Choices |
|---|---|---|
| Repetitions to look into a failure | 5<!-- = settings.tests.repeat_failure --> | 3, 5 or 10 |
| Repetitions before signing | 3<!-- = settings.tests.repeat_check --> | 1, 3 or 5 |
| If a critical question gets worse | It blocks | It blocks, or it asks for a reason |
| Reserved questions | Hidden | Hidden, or in view |
| Invented customers try a draft <!-- settings.invented --> | By themselves | By themselves, only before signing, or never |
| Times that each invented customer asks | 3<!-- = settings.rehearsal.rounds --> | 1, 3 or 5 |
| Limit of what they may cost | $25<!-- = settings.rehearsal.cap --> for each draft | $5, $10, $25, $50 or $100, or no limit |

### Content over time

<!-- settings.review -->

| Setting | Starts at | Choices |
|---|---|---|
| Review a high risk piece after | 6<!-- = settings.review.high --> months | 3, 6 or 12 months |
| Review a medium risk one after | 12<!-- = settings.review.medium --> months | 6, 12 or 24 months |
| When a high risk one expires | The chat stops using it | The chat stops using it, or it only warns |
| <!-- settings.rules -->A figure without a source raises the risk | If that sentence changes | If that sentence changes, always or never |
| May a country make a common policy stricter? | Yes | Yes or no. It can never relax it |
| Working days to sign | 1<!-- = settings.due.high -->, 2<!-- = settings.due.medium --> and 5<!-- = settings.due.low -->, for high, medium and low risk | 1, 2 and 5, or 2, 5 and 10 |

### Data

<!-- settings.trace -->

| Setting | Starts at | Choices |
|---|---|---|
| Keep what was checked in each decision | Yes | Yes or no. The customer's identity is never kept |
| Days that it is kept | 90<!-- = settings.trace.days --> | 30, 90 or 365 |

A company can start at other values, if its files say so. The screen always shows the ones of your company.

### What cannot be changed

<!-- settings.fixed -->

- Whoever edited a change never signs it.
- The AI never signs or recommends approving.
- One person is enough to stop something.
- The gate always checks an action before it runs.
- Every change of settings stays in the history.

## What you can do

| On the screen | What happens | Who may | Can it be undone? |
|---|---|---|---|
| Press a choice <!-- settings.preview --> | It goes to “Your changes”, which says what it would do and what stops it. Nothing is saved yet. **See your changes** takes you there. | Risk and compliance | Yes, **Discard** |
| “Ask for the signature of …” <!-- settings.ask --> | Sends your changes with a reason. | Risk and compliance | Yes, **Withdraw it** |
| **Approve** <!-- settings.decide --> | The change counts from now on. | Another person of Risk, or an owner if there is none | With another change |
| **Approve and delete** | Keeping data for fewer days deletes what is older. The page asks you twice. | The same | **No. What is deleted cannot be recovered** |
| **Reject**, **Reject it** | Nothing changes. It needs a reason. | The same | They can ask again |
| “Go back to «1»” <!-- settings.history --> | Puts the earlier value in “Your changes”, to ask for it. | Risk and compliance | Yes, **Discard** |

Customers do not notice most of these changes. They may notice one: whether the chat stops using a piece that has expired.

## States and messages

| What you read | What it means |
|---|---|
| “It waits for a signature” | Somebody has already asked to change this one. It has to be decided first. |
| “Nobody else can sign it.” | Ask the access administrator for another person. |
| “You can read the settings.” | You do not have permission to change them. |
| A notice in red under your changes | That change cannot be, for example because there are not enough people to sign. |
| Somebody changed it meanwhile | Press **See how it is now**. |

## What happens next

The new value applies to what is asked for from then on. What already waits for a signature keeps the earlier rule. The change stays in the history, with both names and the reason.

## Common questions

### If I ask for two signatures, do drafts already sent need two?

No. They keep the rule that they had when they were sent.

### Why does it not let me choose three signatures?

Because there are not enough people with the permission, apart from the author. Give the permission to somebody first.

## For whoever maintains it

- `assistant/settings.py` has every setting with its starting value and its choices. Code asks for one with `setting(db, company, key)`, and never has the value written.
- A company changes its starting values in `settings.yaml`.
- A setting that nothing uses has `used=False`. A test compares it with the code.
- `desk/settings.py` checks that each change is possible with the people that there are.
