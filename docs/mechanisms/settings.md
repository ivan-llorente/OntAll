---
title: Settings
summary: How each company changes how the console works without touching the program.
also: [configuration, options, defaults, parameters]
code: [assistant/settings.py, desk/settings.py]
tests: [tests/test_settings.py, tests/test_settings_page.py]
settings: [signatures.content.low, signatures.content.medium, signatures.content.high, signatures.country, signatures.policy, signatures.autonomy, tests.repeat_failure, tests.repeat_check, tests.critical_blocks, tests.hide_reserved, unsourced_figure, disagree.ai, disagree.candidates, disagree.within, policies.country_may_tighten, due, trace.keep_values, trace.days]
---
## In short

How many people sign, how many times a test is repeated or how long data are kept are decisions of each company. They are in one place, with a few possible values. Changing one needs another person's signature, counts at once and stays in the history.

## The problem it solves

If those figures were written in the program, changing how many people sign would be a job for a programmer. If they were in a file, nobody would know who changed them.

## How it works

1. The program has a starting value for each one.
2. A company may have another starting value in its file.
3. The console changes it, with a signature. The last one signed counts.
4. The code asks for the value each time that it needs it.

Only some values are possible, and each one says what it would do. You cannot write any figure.
### What is not a setting
Some things cannot be changed, because the product would not be safe:

- Nobody signs what they wrote.
- The AI signs nothing.
- One person can stop something.
- The gate checks every action.

## An example

A company wants two signatures for high risk. The page says that in one department only one person can sign, so a change there would be left waiting. It says it before anybody signs.

## What it does not do

- It does not change what already waits. A request keeps the rule with which it was asked.
- It cannot recover data that were deleted because the days were reduced.

## Where you see it

- In [Settings](../screens/settings.md).
- In [Change a setting](../processes/change-a-setting.md).

## For whoever maintains it

- `SETTINGS` in `assistant/settings.py` is the only place with the starting values. `setting(db, company, key)` gives the one that counts.
- Never write the value in the code, or in a text of the page.
- In the documentation, a figure of a setting is tied to the code, so a test fails if it changes.
