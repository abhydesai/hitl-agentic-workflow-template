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

The checks and the CI workflow are set up, and the code is not built yet.
`docs/work/build-the-template.md` holds the steps, and this file gets the commands to
set the project up and run it when they exist.

## Change the template

`uv sync` installs the tools, and `uv run lefthook install` sets up the pre-commit
hook. `npm run check` runs the formatter check, the linter, the type checker, the
secrets scan and the tests. It needs Node.js and
[gitleaks](https://github.com/gitleaks/gitleaks) as well as uv. `AGENTS.md` says how to
work in the repo.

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

## What it leaves out

A second reviewer, reminders, notifications, a screen for the person, sign-in and an
HTTP interface are not built. `docs/SPEC.md` lists each with where it would attach.

## Licence

MIT. See `LICENSE`.
