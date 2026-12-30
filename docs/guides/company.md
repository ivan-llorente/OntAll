---
title: Add a company
summary: The two ways to have another company, and what each of its files says.
also: [new company, tenant, customer company, knowledge folder, yaml, own content, seed]
tests: [tests/test_bringing.py, tests/test_poc.py, tests/test_the_example.py]
variables: [KNOWLEDGE]
---
## In short

If you have documents, let `bring.py` make the company from them. If you want to write it yourself, copy the folder of the shop of the tests, change its files and load it. The program does not change: nothing in it is about a bank or a shop.

## When to use it

When you want to see the assistant with other content, or to separate the content of two businesses. Each company has its own content, customers, staff and settings.

## Steps

### With documents
Follow [Bring a new company](../processes/bring-a-company.md). It calls the model and costs money.
### By hand
1. Copy `tests/knowledge/tienda-marejada/` into `knowledge/` with another name, in small letters and with hyphens. That name is its address in the web.
2. Change its files:

| File | What it says |
|---|---|
| `company.yaml` | Its name, its countries, the languages of each one and, for complaints, the deadlines that somebody has signed |
| `languages.yaml` | How customers call each thing, the names of the teams and the fixed texts, in every language |
| `people.yaml` | The staff, with their permissions and who is responsible for each one |
| `state.yaml` | The invented customers and their data |
| `questions.yaml`, `cases.yaml` | Its tests. `conversations.yaml` too, if there are rules to pass to a person |
| `critical.yaml` | The tests that are proposed as critical. It can be left out |
| The others, such as `orders.yaml` | The content. A file for each department |

3. Change its `settings.yaml`: time zones, what each action leaves changed, and which team takes the urgent things.
4. Add the public holidays of its countries in `knowledge/holidays/`, if they are not there.
5. Load it: `uv run python load.py my-company`. If something does not fit, it says what and in which file, and it loads nothing.
6. Test it: `uv run python evaluate.py my-company`. It costs money.

The fields of each kind of piece are in [Kinds of piece](../reference/kinds.md). Everything in this repository is public: a real company goes in another place, with the common files of `knowledge/` beside it and the variable `KNOWLEDGE` with the address of that folder. Or it is one of those that `bring.py` makes, which Git does not see.

## How to know that it worked

- `uv run python load.py --list` shows it with `*`.
- It is in the list of companies, in the header of the web.
- Its tests pass.

## How to go back

Taking its folder out of `knowledge/` is not enough: what was loaded stays in the database and in the list of companies. No command deletes a whole company. To begin again without anything, see [Install it](install.md), at the end.
