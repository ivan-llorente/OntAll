---
title: Connect a real system
summary: What to write so that the actions change something in a real system of the company, and what must not change.
also: [integration, api, core banking, crm, backend, adapter, connect, production, not simulated]
---
## In short

Now all the systems are simulated. A real one needs a class with two calls: ask for a change, and read how things are. The rest stays the same: the gate, the confirmation and the reading afterwards. Before real customers, there is more to do than this.

## When to use it

When an action has to change something real. What the simulated ones do is in [Simulated systems](../reference/simulated-systems.md).

## Steps

1. Write a class with the same two calls as `Simulated`, in `assistant/systems.py`:

| Call | What it has to do |
|---|---|
| `ask` | Asks for the change, with a key. It answers `done`, `refused` or `changed`. If there is no answer, it fails |
| `read` | Says how the thing is now, and whether the request with that key was carried out |

2. **Respect the key.** The same key asked twice has to change things once. If the system does not know keys, keep them yourself.
3. **Do not guess.** If you do not know whether it was done, fail. The program tells the customer so and reads again for an hour. After that, a person takes it.
4. **Say `changed`** if what was read to decide is not so any more. The gate decides again.
5. Read from it what the gate needs: the customer and the thing, only those of that customer. Now `Systems` reads them from the table `thing`.
6. Use it in `Systems`, in the place of `Simulated`. The test bench needs to go on with the simulated one.
7. Give it a time limit, shorter than the patience of a customer.
8. Write the tests with a false system that answers, refuses, is late, breaks and answers after having failed.
9. Begin with one action in one country, and in shadow: [Autonomy](../mechanisms/autonomy.md).

### What else is missing for real customers
- A real sign-in, for customers and for staff. Now both are chosen in a list.
- A real identity check. Now a button stands in for the app.
- Encryption, copies and somebody who watches it. Now the web only answers on its own computer.
- What the law of each country asks for the data of customers.

## How to know that it worked

- The tests of `tests/test_confirm.py` pass with the new system.
- If you cut the connection in the middle of an action, the customer reads that it is not known, and not that it is done.
- Asking twice with the same key changes things once.

## How to go back

Turn the action off in **Autonomy**, or use **Stop now**. What was asked and not confirmed goes on being checked, so do not disconnect the system until there is nothing left.
