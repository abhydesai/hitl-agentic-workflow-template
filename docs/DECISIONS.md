# Decisions

A dated log of decisions about this repo: what was chosen, and what was turned down or not
built.

## Keeping this log

- Add an entry when the user decides for or against something that someone might later
  question or redo, for example a feature that was considered and not built. Leave out
  routine implementation detail.
- Add new entries at the end. Don't edit old entries. To reverse a decision, add a new
  entry that names the one it replaces.
- Before proposing a new approach or feature, search this file for an earlier decision on
  it.
- When this file gets long, move the older entries to `docs/decisions/` and link to them
  from here.

## Entry format

```markdown
### YYYY-MM-DD: the decision in one sentence

- Why: the reason, in a sentence or two.
- Rejected or not built: what was turned down, and why.
```

## Log

### 2026-12-05: the engine is Temporal, and no durable execution engine is written by hand

- Why: a team in production would take an existing engine and not build one, and the
  template is meant to be taken towards production. Temporal is free to use, and its
  development server is one command with no Docker.
- Rejected or not built: a small engine of the project's own on SQLite, which shows the
  mechanism but leaves the template owning the hard cases, such as a crash between
  doing a step and recording it. DBOS, a library on Postgres, which is lighter to run
  and less widely used.

### 2026-12-05: the model decides one of three, and a person accepts or declines

- Why: it is the simplest workflow that has both a model's decision and a person's. A
  request is rejected under the policy, accepted under the policy, or sent to a person.
- Rejected or not built: a model that only proposes, with every request going to a
  person, which leaves the model no choice of path. A loop that asks the requester for
  missing information, which adds a second wait and a second kind of person.

### 2026-12-05: the code is general, and refund requests are the one example

- Why: the template shows durable execution with a person in the loop, not one
  business. A person replaces the policy, the requests and the action.
- Rejected or not built: a workflow written for refunds.

### 2026-12-05: a request nobody answers expires after 72 hours with no action

- Why: the four draft specs agreed on it. Silence is not an approval, and a run that
  waits for ever has no outcome.
- Rejected or not built: accepting on expiry. A second reviewer, reminders and
  escalation: the template is about durable execution and the person in the loop, and
  a second reviewer needs reviewers with identities, a notification and a second timer.

### 2026-12-05: the model may be asked again when the process stops before its answer is recorded

- Why: Temporal runs a step again when it did not complete. Once the answer is
  recorded it is never asked for again. The step is tried three times at most, and the
  spec does not say the model is asked exactly once.
- Rejected or not built: requiring the model provider to keep its answer under a key
  and return the same one on a repeat. Most providers have no such key. It attaches at
  the decision model or a gateway in front of it.

### 2026-12-05: a model's answer that is not one of the three goes to a person

- Why: the template already has a person to send an unclear case to, so the request is
  not dropped and the model is not paid again for the same fault.
- Rejected or not built: failing the run, which three of the four draft specs chose.

### 2026-12-05: the real decision model is built on the OpenAI SDK

- Why: the owner's choice. It is the client a production caller uses, and it reaches
  another server with the same interface through its base address.
- Rejected or not built: the OpenAI Agents SDK. A hand-written HTTP adapter.

### 2026-12-05: a person's decision is a Temporal update, not a signal

- Why: the four draft specs agreed on it. An update can be refused by the workflow, so
  a late or second decision changes nothing and the sender is told.
- Rejected or not built: a signal, which is accepted whatever the run's state and
  tells the sender nothing.

### 2026-12-05: the action's key is built from the request's id, and one run is allowed per request id

- Why: the key must be the same on every try and for every run of the same request.
  The outside system refuses a repeat of the key, and that is what keeps the action
  from being done twice. Refusing a second run also saves a second call of the model.
- Rejected or not built: a key from the step's own id, which changes when the request
  is started again.

### 2026-12-05: the policy's text is copied into the run at its start

- Why: a waiting run is judged against the policy it started with, also after the
  file changes or the worker restarts.
- Rejected or not built: the worker reading the policy file when the step runs.

### 2026-12-05: the demonstration stops the worker with a switch in the example's ledger

- Why: the moment between the payment and its recording is too short for a person to
  hit by hand. The switch is off by default, works once and is read only by the
  example.
- Rejected or not built: a pause of ten seconds in the ledger on every run.

### 2026-12-06: a closed run's request id is refused only while Temporal keeps the run

- Why: Temporal refuses a second start of a run's id while its server keeps the run,
  and deletes a closed run after the namespace's retention period. The owner accepted
  that limit on one run per request id.
- Rejected or not built: a record of used request ids kept by the template, so that an
  id stays refused after Temporal deletes its run. It adds a store and a check in
  `start_run`.

### 2026-12-06: a call of the model is limited by the SDK's timeout, not by a deadline on the whole call

- Why: the OpenAI client makes no retries and has a timeout of 110 seconds, inside the
  step's 120-second limit. That timeout holds for each read, so a server that keeps
  sending slowly can run a call past the step's limit, and Temporal can start a second
  paid try while the first is still open. The template leaves this case out.
- Rejected or not built: a deadline of 110 seconds around the whole call in the
  adapter, which a review suggested twice.

### 2026-12-06: a real model is run once on the three sample requests before the first version

- Why: the owner's choice, to check that the real adapter routes the samples as the
  stand-in model does. It was run with `openai/gpt-6.2-sol` through OpenRouter, and the
  README holds the result under "What was run".
- Rejected or not built: checking the first version only with the stand-in model and
  the adapter's tests.

### 2026-12-06: the demonstration is one command that checks its own claims

- Why: the owner watched the demonstration done by hand, in three terminals with
  Ctrl-C and `sqlite3` counts, and found it hard to tell what it showed and whether it
  worked. `python -m refund_example demo` starts the server and the worker itself,
  says what each part shows, and ends with a pass or fail line per claim.
- Rejected or not built: the walk-through by hand as the only way to see it. It stays
  in the README as an extra.

### 2026-12-20: add the community files from agent-repo-template 2026-12-13

- Why: the repo is public, and GitHub's Community standards checklist looks for a code of
  conduct, a contributing guide, a security policy, issue templates and a pull request
  template. All five were added, as in the other templates of the set; security reports
  go through GitHub's private vulnerability reporting.
- Rejected or not built: an email or forwarding address for reports, since the maintainer
  is one person; the Contributor Covenant, whose promise to investigate every report one
  person cannot keep.
