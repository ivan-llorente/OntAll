---
title: Change a policy or an action
summary: How to change what is allowed and see, before signing, what would have happened with real customers.
also: [rule, policy, condition, limit, refuse, new action, compliance, risk]
code: [desk/policies.py, desk/rules.py, desk/replaying.py, "web/app/(staff)/policies/[...rule]/page.tsx"]
tests: [tests/test_policies.py]
settings: [signatures.policy]
---
## In short

A rule has three parts: what it says, what code checks, and what the customer hears if it fails. You change them in a draft. The page shows which decisions of the last 90 days would have been different, and you say if you meant each one. Then somebody else signs. No model decides anything.

## When it begins

- A law or a decision of the company changes a limit or a requirement.
- A human agent reports that a rule refuses what it should not.
- What to fix shows that a rule refuses many customers.

## The way

| Step | Who | Where | Do customers notice? |
|---|---|---|---|
| 1. Change the three parts | Whoever may change the rule | Policies | No |
| 2. See what would have happened | The same person | The same page | No |
| 3. Ask for a signature | The same person | The same page | No |
| 4. Classify some cases and sign | Somebody else, normally of Risk | The review | **Yes, when it is signed** |

## Step by step

### 1. Change the three parts
Open the rule in [Policies](../screens/policies.md). Change together:

| Part | For example |
|---|---|
| What it says | “A direct debit can be returned within 56 days” |
| What code checks | Days since the charge, at most, 56 |
| What the customer hears | Why it cannot be done, and what else there is |

The page warns you if a figure is in one part and is missing from another. Say also which document proves it.

An action is changed in the same way. There you say in which state things have to be, which rules it has to meet and how delicate it is.
### 2. See what would have happened
The program asks [the gate](../mechanisms/gate.md) again, with the values that it saw in the last 90<!-- = desk.replaying.DAYS --> days. It is free, because it calls no model.

For each decision that changes, say **It is what I wanted** or **It should not change**. If one should not change, correct the rule.
### 3. Ask for a signature
Press **Send to review**. Every decision that changes has to be classified before.
### 4. Somebody else signs
In the [review](../screens/reviews.md) they get a sample of 5<!-- = desk.replaying.SAMPLE --> of those cases, without your answers. They classify them. If you do not agree, both see it before they sign.

## Where it can turn off

| What happens | What to do |
|---|---|
| “Define it” | The rule uses a word that no concept explains. Define it in the same draft. |
| A new figure has no source. | Say which document proves it, or it cannot be signed. |
| “There are few decisions: this proves little.” | Read the invented cases with more care. |
| A country needs another limit. | Choose the country. It can only be stricter than the common rule. |
| The rule is doing harm now. | [Stop the action](emergency-stop.md) first. |

## How it ends

The rule counts from when it is published, in the conversations that begin then. The replies about it use the same text, so what is said and what is done go together.

A rule that allows more counts at once wherever the chat already does that action by itself. Where a person does it, a person goes on doing it.

## Time limits

| What | How long |
|---|---|
| To sign | A change of a rule is high risk: 1<!-- = settings.due.high --> working day |
| What can be tried again | The decisions whose values are still kept: 90<!-- = settings.trace.days --> days, unless the settings say another figure |

## For whoever maintains it

- `desk/rules.py` says which data a condition can read, how it is said in words and whether the change widens or restricts.
- `desk/replaying.py` asks the gate again with the values of `gate_value`. What cannot be checked is said, and never supposed.
- `replaying.ready` has to hold before the draft can be sent.
- `NEVER` in `desk/rules.py` has what nobody can write in a condition, such as whose a thing is. The gate always checks that.
