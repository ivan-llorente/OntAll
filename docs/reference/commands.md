---
title: Commands
summary: Every program that is run in the terminal, with its options.
also: [cli, terminal, scripts, options, flags]
---
## How to read it

They are run in the folder of the repository, with `uv run python`. All of them say their options with `--help`. Those that call the model cost money, and say so.

## The list

### bring.py

Takes documents without order and makes a company with them, with its drafts and its tests. It costs money.

```
uv run python bring.py
```

| Option | What it does |
|---|---|
| `--accept-tests` | The tests that it wrote count from now on. |
| `--countries` | Codes, such as ES,PT. |
| `--languages` | Those in which customers write, such as es,ca,en. |
| `--no-run` | Write the tests and do not ask them. |
| `--owner` | The name of whoever signs the content of a new company. |
| `--parallel` | Conversations at once; lower it if the provider complains. |
| `--tests` | About how many tests to write. |
| `--weight` | How much the documents weigh. Without it, it asks. |
| `--yes` | Accept the proposal without asking. |

### docs.py

The documentation of docs/: what each page covers, what still lacks one, and its contents for How it works.

```
uv run python docs.py
```

| Option | What it does |
|---|---|
| `--affected` | Which pages are about code that has changed since a branch and have not been touched. |
| `--write` | Writes the contents of docs/README.md and the lists of the reference again. |

### evaluate.py

Asks the tests to the real model and checks the replies. It costs money.

```
uv run python evaluate.py
```

| Option | What it does |
|---|---|
| `--history` | Lists the experiments, without calling the model. |
| `--import` | Brings in the results of a folder of files. |
| `--limit` | Only this many, spread over all of them. |
| `--model` | The model to test, such as claude-haiku-5-5, gemini-3.8-flash or ollama/qwen3. Without it, the one that the chat uses. |
| `--no-repeat` | Do not ask again what fails. |
| `--note` | What you are trying, to recognise it later. |
| `--only` | Only one kind: questions, cases or conversations. |
| `--parallel` | Conversations at once; lower it if the provider complains. |
| `--release` | The cards to test. Without it, the published ones. |

### explain.py

Fills how-it-works.html with what the real code does.

```
uv run python explain.py
```

### ingest.py

Turns the documents that have a weight into drafts, and can measure how well it does it. It costs money.

```
uv run python ingest.py
```

| Option | What it does |
|---|---|
| `--again` | With --check, from the beginning. |
| `--as` | The id of somebody of the staff: only with what they may read and change. |
| `--check` | Does it apart with the invented documents, and compares what comes out with what was expected. |
| `--source` | The number in its address on the web. |
| `--topic` | Only that topic. |

### load.py

Publishes the content of the files, and brings in the tests and the invented customers and people.

```
uv run python load.py
```

| Option | What it does |
|---|---|
| `--delete` | Deletes a release that nobody uses. |
| `--draft` | Builds a release to test. Customers keep the one that they have. |
| `--export` | Writes what is published as files. |
| `--list` | Shows the releases that there are, and which one customers use. |
| `--note` | Why this release. |
| `--replace` | Loads the files although it undoes what was changed from the web. |
| `--reserved` | A list of questions, as in `knowledge/<company>/questions.yaml`. Each one may also say critical: scam, life, money or tax. |
| `--sources` | Loads the invented documents in Sources, without a weight. |
| `--use` | Publishes a release that is already loaded, also an earlier one. |

### measure.py

Measures how fast the database answers with many invented topics. It calls no model.

```
uv run python measure.py
```

| Option | What it does |
|---|---|
| `--conversations` | Invented conversations. 0 deletes them. |

### measure_disagreements.py

How often the AI is right when it says that something else is already said, with 30 invented articles of the example bank. It calls the API and costs money. It writes nothing in the database.

```
uv run python measure_disagreements.py
```

| Option | What it does |
|---|---|
| `--model` | Another model, to compare it. |
| `--parallel` | How many articles at once. |

### migrate.py

Brings the tables of the database up to date.

```
uv run python migrate.py
```

| Option | What it does |
|---|---|
| `--list` | Shows which migrations have run, and which have not. |

### pictures.py

Takes the pictures of README.md again, in docs/pictures. Run it when a screen that is in them looks different.

```
uv run python pictures.py
```

| Option | What it does |
|---|---|
| `--browser` | The path of a Chromium, instead of the one of Playwright. |

### server.py

Starts what the web asks for its data, at the port 8000 or at the one that you write after it.

```
uv run python server.py
```
