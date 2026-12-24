---
title: Experiments
summary: Runs the prepared tests with the real model, keeps every run, and helps to find where a failure broke.
also: [evaluation, tests, run, failure, diagnosis, compare models, cost, regression]
pages: [experiments]
calls: [tests, test_run, test_stop, test_report, desk/failure_get, desk/failure_answer, desk/failure_cause, desk/failure_probe, desk/failure_stop, desk/failure_return, desk/failure_close, desk/failure_draft]
settings: [tests.repeat_failure]
tables: [experiment, experiment_result, failure]
code: ["web/app/(staff)/experiments/page.tsx", "web/app/(staff)/experiments/shared.tsx", "web/app/(staff)/experiments/[experiment]/page.tsx", "web/app/(staff)/experiments/[experiment]/figures.tsx", "web/app/(staff)/experiments/[experiment]/reply.tsx", "web/app/(staff)/experiments/[experiment]/[question]/page.tsx", "web/app/(staff)/experiments/[experiment]/[question]/broke.tsx", "web/app/(staff)/experiments/[experiment]/[question]/causes.tsx", "web/app/(staff)/experiments/[experiment]/[question]/checks.tsx", "web/app/(staff)/experiments/[experiment]/[question]/shared.tsx", web/lib/experiment.ts, web/lib/happened.ts, web/parts/trace.tsx, evaluate.py, experiments.py, failures.py, diagnosis.py, desk/failing.py]
tests: [tests/test_results.py, tests/test_failing.py, tests/test_diagnosis.py]
---
## In short

An experiment asks the assistant many prepared questions and checks each reply with fixed rules. Every run is kept, so you can compare two. If something fails, the page shows in which part of the system it broke, and a person says the cause.

## Who can open it

Everybody can see the experiments and run them. To look into one failure you have to pick who you are in the header. Only Quality, the owner of the piece and whoever has the failure can decide on it.

Running anything here calls the model, so **it costs money**.

## What you see

### The history

<!-- experiments.history -->Each run has its number, its model, the release of the content, how many pass, its cost and your note. <!-- experiments.checks -->The full checks of the drafts are in a list of their own. <!-- experiments.running -->If one is running, a notice at the top says so. Only one can run at a time.

### One experiment

- <!-- experiment.metrics -->**The figures:** how many pass, how long each conversation takes and what it cost.
- <!-- experiment.where -->**Where it broke:** the parts of the system, with how many failures broke in each one and what to change. Below, how the same tests did with other models.
- <!-- experiment.failures -->**What does not pass:** each failure, how often it passes when repeated, its cause and who has it.
- <!-- experiment.grid -->**The grid:** a cell for each question, to see at a glance how it went.
- <!-- experiment.detail -->**The replies:** each question with what the assistant said, the other attempts and “What happened inside”.
- <!-- experiment.uncovered -->**Topics without questions:** nothing here says how they are answered. **Write a question** begins one.

<!-- experiment.reserved -->Of a reserved question you only see how it ended, unless you are Quality, Risk or independent control.

### One failure

- <!-- failure.broke -->**Where it broke:** what the code sees, whether it is sure (“Code shows it” or “To be confirmed”) and what to change.
- <!-- failure.path -->**The way through the system:** each part says “Right”, “Broke”, “Perhaps”, “Not reached” or “Not known”.
- <!-- failure.models -->**The same question with other models:** if every model fails, look at the content first.
- <!-- failure.answered -->**What it answered:** the reply that fails beside one that passes.
- <!-- failure.facts -->**What can be checked:** at the side, the topic that opened, whether the card was delivered, and what the test looks for.
- <!-- failure.history -->**What has been done:** each step, by whom and when.

## What you can do

### Run the tests

| On the screen | What happens | Who may | Can it be undone? |
|---|---|---|---|
| **Short test**, **Everything**, “Questions”, “Requests to act”, “When a person comes in” <!-- experiments.run --> | Runs those tests. The button says how many there are and about how much it costs. | Everybody | **Stop** ends it. What was done is paid |
| **Model**, **Cards**, **What are you trying?** <!-- experiments.choices --> | Choose the model, the release of the content and a note for the history. | Everybody | Yes, before you run |
| “Repeat failures 5 times” <!-- experiments.repeat --> | What fails is asked again, to know whether it always fails. The starting value is 5<!-- = settings.tests.repeat_failure -->. | Everybody | Yes, before you run |
| **Stop** | Ends the run after the conversations that have begun. | Everybody | Yes, run it again |
| **See how it goes** | Opens the run that is going on. | Everybody | Nothing changes |
| **See the tests** <!-- experiments.tests --> | Opens the list of [tests](tests.md). | Everybody | Nothing changes |

### Read an experiment

| On the screen | What happens | Who may | Can it be undone? |
|---|---|---|---|
| **Read the next failure** <!-- experiment.next-failure --> | Takes you to the next reply that does not pass. | Everybody | Nothing changes |
| “Run it again”, “Run the same tests”, “Run only what did not pass” <!-- experiment.again --> | Makes a new experiment, compared with this one. It costs money. | Everybody | Stop it |
| **Compare with** <!-- experiment.compare --> | Puts another run beside this one: fixed, broken, the same, and what differs between them. | Everybody | Yes, choose “Nothing” |
| **Download results** <!-- experiment.download --> | Saves a file with all the replies. | Everybody | Nothing changes |
| “Doubt what passes too” <!-- experiment.doubt --> | Shows some replies that pass, chosen by chance. The checks look for words and figures, and do not judge the rest. | Everybody | Nothing changes |

### Look into a failure

These steps are in the order of the page. Quality, the owner of the piece and whoever has the failure may do them.

| On the screen | What happens | Can it be undone? |
|---|---|---|
| “Is it correct for the customer?” **Yes**, **No**, **I do not know** <!-- failure.correct --> | If yes, the suspect is the test, and **Correct the test** opens it. If no, you choose the cause. | Yes, answer again |
| **Ask for a reading** <!-- failure.reading --> | Somebody who reviews that language reads the reply and answers. | No |
| **Save the cause** <!-- failure.cause --> | Says where it broke. If the facts do not support it, you have to write why. | Yes, choose another |
| **It is not mine**, **Return it to Quality** <!-- failure.assigned --> | The cause sends the failure to whoever can correct it. If that is not you, give it back with a reason. | Yes |
| **Change it in a draft**, **Create a draft** <!-- failure.draft --> | Opens the piece in a draft. | Yes, discard the draft |
| **Check it** <!-- failure.check-text --> | Checks the saved text again with the test as it is now. It is free. | Nothing changes |
| **Repeat**, **Do it again** <!-- failure.check-topic --> | “Opening the right topic”: if it passes now, the problem is how the topic is chosen. It costs money. | Nothing changes |
| **Repeat** <!-- failure.check-card --> | “With this card only”: if it passes, the neighbouring cards get in the way. It costs money. | Nothing changes |
| **Stop** <!-- failure.stop --> | Ends a check that is going on. | Yes, repeat it |
| **Confirm that it is solved** <!-- failure.confirm --> | Repeats the question. If it passes every time, the failure closes by itself. It costs money. | Nothing changes |
| **Close it by hand**, **Close it** <!-- failure.close --> | Closes it with your reason. | If it fails again, another failure opens |
| **Read the next one** <!-- failure.next --> | Goes to the next failure of the experiment. | Nothing changes |

Customers notice none of this. Only a signed draft changes what they get.

## States and messages

<!-- failure.state -->

| State of a failure | What it means |
|---|---|
| Nobody has looked at it | It is new. |
| Being looked at | Somebody has begun to answer the questions of the page. |
| Somebody has it | It has a cause, and a person who can correct it. |
| It did not happen again | It passed every time it was repeated. It is not solved. |
| Solved | It passed in a later experiment, and when it was repeated on purpose. |
| Closed by hand | Somebody closed it, with a reason. |

| When repeated | What to do |
|---|---|
| 0 of 5 | It always fails. Start here. |
| 1 to 4 of 5 | Sometimes it passes. Compare two of its answers. |
| 5 of 5 | It did not happen again. Keep an eye on it. |

| What you read | What it means |
|---|---|
| “No answer” | The provider of the model did not answer. It does not count as a failure. |
| “Not checked” | The card that the question needs is not in that release. |
| “… is not set” | The key of the model is missing. Put it and start the server again. |
| “Some tests are already running” | Wait until they finish, or stop them. |
| Somebody changed the failure meanwhile | Press **See how it is now**. |

## What happens next

A failure with a cause appears in the [inbox](inbox.md) of whoever has it. They change the piece or the test. After the change is published, run the tests again: if the question passes, the page offers to confirm it.

## Common questions

### Why does the same question pass once and fail the next time?

Because the model does not write the same twice. That is why what fails is repeated. The first attempt is the one that counts.

### Does a pass mean that the reply is good?

It means that it has the right topic, figure, action and language. Nobody has judged whether it sounds natural. Read some of them.

### Does code decide the cause?

No. It says which part was the first one that was not right, and what shows it. A person says the cause, and it is only proved when the question improves.

## For whoever maintains it

- `evaluate.py` runs the tests and `items.py` checks them. The same can be done in the terminal, with `uv run python evaluate.py`.
- `diagnosis.py` follows a reply through the parts of the system, in order: signals, passing to a person, country, links, topic, content, answer, action, policy, language and test.
- `failures.py` keeps one failure for each question, whatever the number of runs where it fails.
- `desk/runs.py` lets only one thing call the model at a time in the whole program.
- Every result keeps the version of its question, so two runs say when they are not comparable.
