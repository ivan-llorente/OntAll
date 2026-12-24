---
title: Add a setting
summary: How to let each company decide something that the program had fixed.
also: [new setting, option, configuration, default, parameter]
---
## In short

A setting is a line with its starting value and what else it can be. Code asks for it each time that it needs it, and never has the value written. The screen shows it by itself.

## When to use it

When two companies would answer differently, and neither is wrong. If one of the answers would be dangerous, do not make it a setting: that nobody signs what they have written is not one.

## Steps

1. Write it in `SETTINGS`, in `assistant/settings.py`: its name, its starting value, the choices and one sentence. Only those choices are valid.
2. Put it in its group, in `GROUPS` of `desk/settings.py`. There you also say what each choice does, which people read before they sign.
3. Where it is needed, ask for it with `setting(db, company, key)`. Ask each time: do not keep it.
4. If nothing uses it yet, write `used=False`. The screen says **Not used yet**. A test compares it with the code.
5. If a company begins with another value, write it in `settings:` of its part of `knowledge/settings.yaml`.
6. Write the tests: with each value, and that changing it counts at once.
7. Explain it in the page of what it changes, and claim it in `settings` of its header. Run `uv run python docs.py --write` for the [list](../reference/settings.md).

## How to know that it worked

- It is in [Settings](../screens/settings.md), with its starting value.
- Another person signs a change, and the next thing that needs it uses the new value.

## How to go back

Anybody who may propose it can put the earlier value again, with a signature. To take it out of the program, take out its line, its group and its use. What was signed stays in the history.
