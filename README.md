# Human-in-the-Loop Agentic Workflow template

A small project to start from when a language model decides what happens to a request
and a person signs off on some of them. A request comes in, the model rejects it,
accepts it or sends it to a person, and the person accepts or declines. An accepted
request leads to one action on an outside system.

The wait for the person can last minutes or days, so the workflow is asynchronous and
its execution is durable: a run goes on from where it was after the process stops and
starts again. This project does not write that machinery. It runs on
[Temporal](https://temporal.io), an open-source durable execution engine, which keeps
each run's history, its timer and the results of its steps.

It is a template, not a finished product. It builds the least that makes the system
work, puts each part that differs between uses behind a swap point, and lists what it
leaves out and where each would attach.

## How it works

![The commands, the Temporal server, the worker and the two swap points](docs/images/architecture.svg)

Three things run on a person's machine: Temporal's development server, one worker of
this project, and short commands that start a run, send a person's decision or read a
run's state.

1. `start` reads a request and a policy and starts a run, one per request.
2. The model reads the request against the policy and decides: reject, accept or ask a
   person. Temporal records the answer, and a run that resumes uses it.
3. A request sent to a person waits for `decide`. If nobody decides within 72 hours,
   the run ends with no action.
4. An accepted request leads to the action. The outside system gets a key built from
   the request's id and refuses a repeat of it, so the action is done once also when
   the process stopped around it.

The code names no domain. One example ships with it: refund requests, with a refund
policy, three sample requests and a local stand-in for the system that pays. It runs
with a stand-in model that has fixed answers, so it needs no account and no key. A real
model is set in configuration.

Each part is described in `docs/SPEC.md`.

## Make it your own

1. Create a new repo from this one, under your workflow's own name.
2. Open a coding agent in the repo and say what the workflow is for.

The agent then follows `docs/agents/START.md`. It takes these steps, which you can also
take by hand:

1. It asks about the use: the requests, the policy, the person who decides, the model,
   the action on the outside system, and where Temporal runs.
2. It runs the example and the demonstration as they are.
3. It compares your answers with what is built, and lists which parts your use needs
   replaced or added. You agree the list before any code changes. For many uses the
   list is a use case of your own and nothing else.
4. It makes the repo yours: the name, the README, the spec's overview, the changelog
   and the project's settings.

## Run the example

It needs [uv](https://docs.astral.sh/uv/) and Temporal's `temporal` tool. On macOS,
`brew install temporal` installs the tool; on Linux or macOS,
`curl -sSf https://temporal.download/cli.sh | sh` does too. Then, in the project's
folder:

```sh
uv sync
mkdir -p .local
temporal server start-dev --db-filename .local/temporal.db
```

The server keeps every run in `.local/temporal.db` and shows them at
`http://localhost:8233`. It runs until stopped. In a second terminal, start the worker:

```sh
uv run python -m refund_example worker
```

In a third terminal, start the three sample requests:

```sh
for request in refund_example/sample_requests/*.json; do
  uv run python -m refund_example start "$request"
done
```

| Request | The stand-in model's answer | How the run ends |
|---|---|---|
| `refund-1001`, a lamp ordered five months ago | Reject | `rejected`, no payment |
| `refund-1002`, a mug that arrived broken, 12.50 | Accept | `action_done`, one payment |
| `refund-1003`, a jacket for 180.00, changed mind | Ask a person | Waits for `decide` |

`status` prints a run's state as JSON, and `decide` sends a person's decision to a run
that waits. A run is at `deciding` until the model's step ends, so run `status` until
it shows `waiting_for_person` before sending `decide`:

```sh
uv run python -m refund_example status refund-1003
uv run python -m refund_example decide refund-1003 accept --by sam
```

`status` reads the run through the worker, so it fails while no worker runs. `decline`
in place of `accept` closes the run with no payment. A second `start` for the
same request, or a second decision, is refused: the command prints the error and
returns 1.

The stand-ins keep their files in `.local/`: `model_calls.sqlite` records each call of
the stand-in model, and `payment_ledger.sqlite` holds the payments. Delete the folder
to start again from nothing.

### A real model

The worker calls a real model through the OpenAI SDK when `HITL_MODEL` is `openai`.
Copy `.env.example` to `.env`, set `HITL_MODEL=openai`, fill in `OPENAI_API_KEY` and
`HITL_OPENAI_MODEL`, and start the worker with it:

```sh
uv run --env-file .env python -m refund_example worker
```

`OPENAI_BASE_URL` reaches another server that speaks the same interface, such as a
gateway. Every setting, with its default, is in the settings table of
`docs/spec/workflow.md`.

## Stop the processes in the middle of a run

The demonstration shows two things:

- A request waiting for a person survives the worker and the server stopping: its
  model is called once and its payment is made once.
- A stop right after a payment does not pay twice: the action step runs again with the
  same key, and the ledger returns the first receipt.

One command runs both, in about 40 seconds:

```sh
uv run python -m refund_example demo
```

It starts its own Temporal server on port 7234, with the web view at
`http://localhost:8234`, and its own worker, keeps their files and output in
`.local/demo/`, and stops both when it ends. It empties `.local/demo/` when it starts
and leaves the rest of `.local/` alone. It prints a line before each step and ends with
one line per claim, and returns 0 when every claim passes:

```text
Claim                                  Expected  Actual
refund-1003: calls of the model               1       1  PASS
refund-1003: payments                         1       1  PASS
refund-1002: payments                         1       1  PASS
refund-1002: tries of the action step         2       2  PASS
refund-1002: tries of the model step          1       1  PASS
```

The tries are read from the run's history in Temporal. Part 1 stops the worker and the
server while `refund-1003` waits, starts both again, and sends an accept. Part 2 starts
the worker with a switch that makes it exit right after it pays `refund-1002`, then
starts it again; Temporal runs the step again once its 30-second time limit has passed.

### The same by hand

The two walk-throughs below do the same steps in three terminals. Each starts by
deleting `.local/`, which removes every run on the local server, the model's calls and
the ledger when `HITL_LOCAL_FOLDER` is left at its default. Keep a copy of the folder if
anything in it is needed.

Stop during the wait:

1. Start from an empty `.local/` folder: stop the worker and the server, delete the
   folder, and start both again as above. Start `large_amount_changed_mind.json`, and
   run `status refund-1003` until it shows `waiting_for_person`.
2. Stop the worker and the server with Ctrl-C, then start both again with the same
   commands.
3. `status refund-1003` shows the run still at `waiting_for_person`, with the model's
   decision. Send an accept with `decide`, and run `status refund-1003` until it shows
   `closed` with the outcome `action_done`.
4. The stand-in model was called once for `refund-1003`, the ledger holds one
   payment for its key, `action-refund-1003`, and the run's history shows each step
   tried once:

```sh
sqlite3 .local/model_calls.sqlite "SELECT request_id, COUNT(*) FROM calls GROUP BY 1"
sqlite3 .local/payment_ledger.sqlite "SELECT idempotency_key FROM payments"
temporal workflow show -w request-refund-1003
```

Stop around the action:

1. Stop the worker and the server, delete `.local/`, and start the server again as
   above, with `mkdir -p .local` first. Start the worker with the switch that makes it
   exit right after a payment:

   ```sh
   HITL_STOP_AFTER_PAYMENT_FOR=refund-1002 uv run python -m refund_example worker
   ```

2. Start `small_amount_item_damaged.json`. The ledger writes the payment and the
   worker exits before the step returns. The switch works once for that request.
3. Start the worker again, with or without the switch. Once the step's 30-second time
   limit has passed, Temporal runs the step again with the same key, and the ledger
   returns the first payment's receipt.
4. The ledger holds one payment for `action-refund-1002`, and the run's history, at
   `http://localhost:8233` or from `temporal workflow show -w request-refund-1002`,
   shows the action step with two tries and the model step with one. The tries are the
   `attempt` field of each step's start event: 2 for `perform_action` and 1 for
   `decide_on_request`.

## What was run

The demo command was run on December 6, 2026, with the `temporal` tool 1.10.1, and
printed the five lines above, each a pass.

Both walk-throughs were run on December 6, 2026, as written above, with the `temporal`
tool 1.10.1 and the stand-in model, from an empty `.local/` folder each time. The
owner watched the second run of them in Temporal's web view.

| Walk-through | Request | Calls of the model | Payments | Tries of the action step |
|---|---|---|---|---|
| Stop during the wait | `refund-1003` | 1 | 1 | 1 |
| Stop around the action | `refund-1002` | 1 | 1 | 2 |

Each run closed as `action_done` with one call of the model and one payment, after its
processes had stopped in the middle of it. In the second, the action step ran twice
and the ledger returned the first receipt for the repeated key, so the payment was
made once.

The processes were stopped with SIGTERM, not Ctrl-C, because the commands ran from a
script. The tries come from each run's history, read as the walk-throughs show.

The three sample requests were also run once with a real model, `openai/gpt-6.2-sol`
through OpenRouter, set with `HITL_MODEL=openai` and `OPENAI_BASE_URL`, from an empty
`.local/` folder.

| Request | The model's answer | How the run ended | Tries of the model step |
|---|---|---|---|
| `refund-1001` | Reject | `rejected`, no payment | 1 |
| `refund-1002` | Accept | `action_done`, one payment | 1 |
| `refund-1003` | Ask a person | Waits for `decide` | 1 |

The real model sent each request where the stand-in model's fixed answer sends it, on
its first try, and named the policy's rule in each reason.

## Put in a use case of your own

A use case is three things, put together in a `UseCase` from
`hitl_workflow/swap_points.py`: the policy's text, the stand-in model's fixed answers,
and the outside action. `refund_example/` is one, and a new one is a folder beside it
with the same parts:

- A policy, as text the model reads with each request.
- Fixed answers for the stand-in model, by request text, so the use case runs without
  a key. With a real model they are not read.
- A class with the `perform` method of the `OutsideAction` protocol. It does the action
  once per key: a repeat of a key with the same payload returns the first receipt and
  does nothing more, and a key used again with another payload raises `ActionRefused`.
  It also raises `ActionRefused` when the outside system refuses, and the step is not
  tried again.
- A `build_use_case` function and a `__main__.py` that passes the use case to
  `run_command`, as `refund_example/__main__.py` does.
- Request files: JSON with `request_id`, `text`, and `action_payload`, the data the
  action needs.

A different model is a class with the `decide` method of the `DecisionModel` protocol,
chosen in `build_decision_model` in `hitl_workflow/run_worker.py`.

## Change the template

`uv sync` installs the tools, and `uv run lefthook install` sets up the pre-commit
hook. `npm run check` runs the formatter check, the linter, the type checker, the
secrets scan and the tests. It needs Node.js,
[gitleaks](https://github.com/gitleaks/gitleaks) and the `temporal` tool as well as uv,
because one test runs the demonstration. `AGENTS.md` says how to
work in the repo.

## What it leaves out

A second reviewer, reminders, notifications, a screen for the person, sign-in and an
HTTP interface are not built. `docs/SPEC.md` lists each with where it would attach.

## Licence

MIT. See `LICENSE`.
