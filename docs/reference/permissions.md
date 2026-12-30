---
title: Permissions
summary: The twelve permissions, what each one allows and how it can be limited.
also: [roles, rbac, verbs, matrix, who can]
---
## How to read it

How they work is in [Permissions](../mechanisms/permissions.md), and how they are given, in [Give, cover and suspend access](../processes/give-access.md).

Two things can never go together: independent control with anything else, and the access administrator with a permission that signs content.

## The list

| Permission | Its name in the code | What it lets somebody do | It can be limited to |
|---|---|---|---|
| Head of a department | `owner` | You can propose changes to any piece and sign those of their departments. You can stop a piece of their departments and add its sources. | Departments, countries, kinds of piece |
| Market reviewer | `market` | You can propose and sign what affects their countries, and stop a piece there. | Countries, Departments, kinds of piece |
| Risk and compliance | `risk` | You can propose policies, settings and who looks at each incident, and sign policies, actions and settings. You can stop a piece, and read the conversations with customers' data masked. | Departments, countries, kinds of piece |
| Quality | `quality` | You can read everything, with customers' data masked, propose changes to any piece and sign how a test is written. You never sign a piece. | Departments, countries |
| Owner of actions | `actions` | You can propose how much the assistant does by itself, and sign it when somebody else wrote it. You can move approved phases on and stop an action. | Departments, countries |
| Access administrator | `access` | You can give and remove permissions, with the agreement of whoever is responsible, and add sources. You never sign a piece. | — |
| Independent control | `audit` | You can read everything, with customers' data masked, and export it. You cannot change anything. | — |
| Human agent | `care` | You can handle the cases and report a fault. | Departments, countries |
| On call | `on_call` | You can stop any piece or action in an emergency, and sign when an earlier version is restored. | Departments, countries |
| Second signer | `second_signer` | You can give the second signature that some actions on a customer's data need. | Departments, countries |
| Language reviewer | `language_reviewer` | You can review the texts in their languages. | Languages |
| Supervisor | `supervisor` | You supervise the cases: you say who takes each one, and authorise the exceptions that a policy admits. You never authorise what you have asked for. | Departments, countries |

### What each one allows

These are the verbs that the server asks for in each call. A verb that is limited to some kinds of piece says so.

| Verb | Who has it |
|---|---|
| `add_source` | Head of a department, Access administrator |
| `ask_restore` | Head of a department, Risk and compliance |
| `change_settings` | Risk and compliance |
| `export` | Independent control |
| `give_access` | Access administrator |
| `handle_case` | Human agent |
| `move_phase` | Owner of actions |
| `note_finding` | Independent control |
| `propose` | Head of a department, Market reviewer, Risk and compliance (only policy, review, role, incident, department), Quality, Owner of actions (only autonomy) |
| `read` | Head of a department, Market reviewer, Risk and compliance, Quality, Owner of actions, Access administrator, Independent control, Human agent, On call, Second signer, Language reviewer, Supervisor |
| `resume` | Head of a department, Market reviewer, Risk and compliance, Owner of actions (only action) |
| `reveal` | Risk and compliance, Quality, Independent control |
| `see_conversation` | Risk and compliance, Quality, Independent control, Human agent |
| `sign_as_actions` | Owner of actions |
| `sign_as_market` | Market reviewer |
| `sign_as_owner` | Head of a department |
| `sign_as_risk` | Risk and compliance |
| `sign_language` | Language reviewer |
| `sign_restore` | On call |
| `sign_second` | Second signer |
| `sign_test` | Quality |
| `stop` | Head of a department, Market reviewer, Risk and compliance, Owner of actions (only action), On call |
| `supervise` | Supervisor |
