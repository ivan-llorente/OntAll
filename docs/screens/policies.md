---
title: Policies
summary: The rules that decide what the assistant may do, what customers hear, and what a change would have done.
also: [rules, conditions, actions, limits, gate, what would have happened, replay, level]
pages: [policies]
calls: [desk/policy_list, desk/policy_get, desk/policy_save, desk/policy_replay, desk/policy_wanted, desk/policy_sound, desk/policy_sounds_right]
settings: [policies.country_may_tighten]
tables: [replay, replay_case, replay_check, rule_sound]
kinds: [policy]
code: ["web/app/(staff)/policies/page.tsx", "web/app/(staff)/policies/[...rule]/page.tsx", "web/app/(staff)/policies/[...rule]/conditions.tsx", "web/app/(staff)/policies/[...rule]/shared.ts", web/parts/told.tsx, desk/policies.py, desk/rules.py, desk/replaying.py]
tests: [tests/test_policies.py]
---
## In short

A policy says what has to be met before the assistant acts, whatever the customer says. Code checks it every time. Here you read the rules, change them in a draft and see which real decisions of the last 90 days would have been different.

## Who can open it

Everybody with a permission in the company can read them. Whoever may propose changes to that rule can edit it. If you may only do it in one country, choose that country first.

## What you see

### All the rules

- <!-- policies.policies -->**Policies:** what has to be met, such as “the order is less than 14 days old”.
- <!-- policies.actions -->**Actions:** what the assistant can do. Each one has conditions of its own, its policies and its level.
- <!-- policies.marks -->The last column says which countries have a rule of their own, how many times the staff has reported it, and its drafts.

### One rule

A policy has three forms that have to say the same:

| Form | Who reads it | For example |
|---|---|---|
| <!-- policy.rule -->What it says | People, and the assistant | “Orders can be returned within 14 days.” |
| <!-- policy.conditions -->What the code checks | The gate | “Days since delivery, is at most, 14” |
| <!-- policy.hears -->What the customer hears if it is not met | Customers, in their language | “The 14 days to return it have passed.” |

An action also has:

- <!-- policy.level -->**What it takes to do it:** its level, such as asking the customer to confirm.
- <!-- policy.met -->**The policies that it has to meet.** **Open it** goes to each one.

Around the rule you see:

- <!-- policy.way -->Whether your change widens the rule, restricts it or does both.
- <!-- policy.match -->“Do they match?”: code compares the figures and terms of the three forms. A person reads the rest.
- <!-- policy.by-country -->What each country has. The ones with a rule of their own do not change with the common one.
- <!-- policy.others -->Other drafts with the same rule.
- <!-- policy.date -->When it has to be reviewed next.

### What would have happened

<!-- policy.replay -->When you save a change, the gate is asked again with the real decisions of the last 90<!-- = desk.replaying.DAYS --> days. It says how many stay the same, become allowed, become refused or cannot be checked. The identity of the customers is not used, and no model is called.

<!-- policy.invented -->With fewer than 20<!-- = desk.replaying.FEW --> decisions, it proves little. So the page adds invented cases, just on the limit of what changes. They are marked.

## What you can do

| On the screen | What happens | Who may | Can it be undone? |
|---|---|---|---|
| **Country** <!-- policy.country --> | Shows the common rule or what one country has. | Everybody | Nothing changes |
| **Add a condition**, **Remove** | Changes what the code checks. Choose the datum, the comparison, and a value or another datum. | Whoever may change the rule | Yes, before you save |
| **Where it comes from** <!-- policy.source --> | Says which document proves the rule. A new figure without a source cannot be approved. | Whoever may change the rule | Yes, before you save |
| **Save in the draft** <!-- policy.save --> | Keeps it in a draft. **Undo what is not saved** goes back to what was saved. | Whoever may change the rule | Yes, discard the draft |
| “Hear it in Spanish” <!-- policy.sound --> | The model writes how it would sound to customers in each language. **It costs money**, and the page says how much. **Hear it again** asks once more. | Whoever may change the rule | Nothing changes |
| **It sounds right** <!-- policy.sound-right --> | Notes that a native speaker has read it. | A reviewer of that language | No |
| **It is what I wanted**, **It should not change** <!-- policy.classify --> | Says of each decision that changes whether you meant it. | Whoever wrote the draft | Yes, answer again |
| **Try it again** | Asks the gate again, if it failed. | Whoever wrote the draft | Nothing changes |
| **Send to review** <!-- policy.send --> | Asks for the signature. Every case has to be classified first. | Whoever wrote the draft | Yes, withdraw it |

Whoever signs the change classifies a sample of 5<!-- = desk.replaying.SAMPLE --> cases before seeing your answers. They do it with **Send my answers**, in [Review](reviews.md).

Customers get nothing new until the draft is signed and published.

## States and messages

| What you read | What it means |
|---|---|
| “Define it” <!-- policy.define --> | The rule uses a term that no concept explains. The draft cannot be sent until somebody defines it. |
| “Look at it” | A figure is in one form and is missing from another. |
| “It does not say 14 days.” | How it sounds in that language has lost something. |
| “The rule has changed since this was tried.” | It is tried again by itself for whoever wrote it. |
| “There are few decisions: this proves little.” | Few customers have asked for this. Read the invented cases. |
| “What you have written is not saved.” | You chose another country. Save, or choose it again to lose what you wrote. |
| The notice about phases <!-- policy.phases --> | A wider rule counts at once where the chat already does the action by itself. Where a person does it, a person goes on. |
| Somebody changed it meanwhile | Press **See how it is now**. |

## What happens next

Risk signs the change. Once it is published, the gate uses it in new conversations. Nobody has to change a program.

## Common questions

### Can the assistant make an exception?

No. It can neither change a rule nor go past it. A supervisor can authorise an exception in a case, if the policy admits it.

### May a country have a softer rule than the common one?

No. It may be stricter, if [Settings](settings.md) allows it, and it can never relax it.

### Why are some decisions impossible to check?

Their values have expired, or the new rule needs a datum that nobody looked at then. Nothing is supposed.

## For whoever maintains it

- `desk/rules.py` reads and writes the conditions, compares the three forms and says whether a change widens or restricts.
- `desk/replaying.py` asks the same gate as the chat, `knowledge/check.py`, with the values kept of each decision.
- It looks at the last 5,000<!-- = desk.replaying.MOST --> decisions at most, and shows 20<!-- = desk.replaying.SHOWN --> of those that change.
- A draft with a policy cannot be sent until `replaying.ready()` says so.
- What data a condition can use is in `knowledge/model.yaml`.
