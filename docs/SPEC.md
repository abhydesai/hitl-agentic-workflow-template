# Spec

How the whole app works. Update it in the same change that alters how the app works.

## Keeping this file short

This file stays an overview that can be read in one sitting. When a section grows past
about a page, move its detail to `docs/spec/<area>.md` and leave here a short summary with
a link to that file. A reader starts here and opens only the area files the task needs.

## What each section holds

- "What the app does": what the app is, who it is for and what it does for them.
- "How it works": the main parts of the app and how they connect, with an architecture
  diagram of the app whose file is in `docs/images/`.
- "Areas": one entry per area, with a short summary and a link to its file in
  `docs/spec/` if it has one.

## What the app does

`hitl-agentic-workflow-template` is a Human-in-the-Loop Agentic Workflow. A request
comes in, a language model decides what happens to it, and for some requests a person
accepts or declines before anything is done.

The model reads the request against a policy and decides one of three things: reject
it, accept it, or send it to a person. An accepted request, by the model or by the
person, leads to one action on an outside system. A rejected or declined request leads
to none.

The wait for the person can last minutes or days, so the workflow is asynchronous, and
its execution is durable: a run goes on from where it was after the process stops and
starts again. The project does not write that machinery. It runs on
[Temporal](https://temporal.io), an open-source durable execution engine, which keeps
each run's history, its timer and the results of its steps.

The project is a template. Someone starts from it and changes it for their own use, so
it builds little, puts each part that differs between uses behind a swap point, and
lists what it leaves out and where each would attach. A swap point is a part with one
built choice that someone starting from the template is likely to replace.

The code is about a request, the model's decision, a person's decision and an action.
It names no domain. One example ships with it: refund requests, with a refund policy,
three sample requests and a local stand-in for the system that pays.

## How it works

![The commands, the Temporal server, the worker and the two swap points](images/architecture.svg)

Three things run on a person's machine: Temporal's development server, one worker of
the project, and short commands that start a run, send a person's decision or read a
run's state. The server keeps every run in a file. The worker holds no state of its
own, so it can stop and start at any time.

The path of one request:

1. The `start` command reads a request and the policy, and starts a run. The run's id
   is built from the request's id, so a second start for the same request is refused
   while Temporal keeps the first run, which for a closed run is the namespace's
   retention period.
   The policy's text and the time limit for the person are copied into the run.
2. The workflow runs its first step, the model's decision. The decision model reads
   the request's text and the policy and answers reject, accept or ask a person, with
   a reason. Temporal records the answer in the run's history.
3. On reject the run closes with no action. On accept it goes to step 5.
4. On ask a person, the run waits. A person reads the run with `status` and sends
   accept or decline with `decide`. The workflow takes the first decision sent while
   it is waiting and refuses any other. A decline closes the run with no action. If
   nobody decides within the time limit, 72 hours by default, the run closes as
   expired with no action.
5. The workflow runs its second step, the action. The outside system gets the
   request's payload and a key built from the request's id. It does the action once
   and gives a receipt, and for a key it has seen it returns the first receipt and does
   nothing more.
6. The run closes with its outcome and the receipt.

### What durable means here

| What can happen | What the run does |
|---|---|
| The worker stops while the run waits for a person | Nothing is lost. The wait and its timer are in the server. A restarted worker takes the person's decision |
| The server stops and starts again with the same file | The run and its timer are as they were |
| The worker stops after the model's answer was recorded | The recorded answer is used. The model is not asked again |
| The worker stops while the model is being asked, before the answer is recorded | The step runs again, so the model may be asked again. It is tried at most three times |
| The worker stops after the outside system did the action, before Temporal recorded it | The step runs again with the same key. The outside system returns the first receipt and does nothing more |

A step can run more than once, so the project does not say a step runs exactly once.
The action is done once because the outside system refuses a repeat of its key.

### When the model does not give a usable answer

| What happened | What the run does |
|---|---|
| The call failed or timed out | The step is tried again, at most three times in all. After the third failure the run fails and shows as failed in Temporal's web view |
| The model is not set up, for example no key | The run fails at once. It is not tried again |
| The answer arrived and is not one of the three | The request goes to a person, with that as the reason. The model is not asked again |

### Swap points

| Swap point | What is built |
|---|---|
| The decision model | A stand-in with fixed answers, used by default and in every test, and an adapter built on the OpenAI SDK, chosen in configuration |
| The outside action | The example's local payment ledger, a SQLite file |
| The use case: the policy, the sample requests and the action | The refund example in `refund_example/` |
| How a request and a person's decision come in | The commands. Each calls a function of `run_client.py` |

## Features

| Feature | Kind |
|---|---|
| A run started from a request, one run per request id while Temporal keeps the run | Core |
| The model's decision as a recorded step: reject, accept or ask a person, with a reason | Core |
| The wait for a person, who accepts or declines; a late or second decision is refused | Core |
| One timer: an unanswered request expires with no action | Core |
| The action as a step with a key the outside system refuses to repeat | Core |
| The stand-in model with fixed answers, with no account and no key | Core |
| The adapter for a real model on the OpenAI SDK | Core |
| The refund example: a policy, three sample requests and a payment ledger | Core |
| The commands `worker`, `start`, `decide` and `status` | Core |
| The demonstration, one command: stop the processes during the wait and around the action, and check one call of the model and one payment | Core |
| The name of the person who decided, recorded and not checked | Extra |

## Not built, and where each attaches

| Feature | Where it attaches |
|---|---|
| A second reviewer, reminders and escalation | The wait step of the workflow. It needs reviewers with identities, a notification and a second timer |
| A durable execution engine written by hand | Nowhere. Execution stays in Temporal |
| Telling the person that a request waits for them: email, chat | A new step before the wait, behind a swap point of its own |
| A list of the requests that wait, a screen for the person | `run_client.py`, with Temporal's search over runs |
| An HTTP interface for requests and decisions | A service that calls the functions of `run_client.py` |
| Sign-in, and a check of who may decide | The same service, before `submit_person_decision` |
| Asking the requester for missing information | A second wait in the workflow, before the model's decision is final |
| A model that calls tools, or several model steps | Inside the decision model, or as further steps before the decision |
| An answer kept by the provider under a key, so that the model is never asked twice | The decision model, or a gateway in front of it |
| Sending the request to a person when the model stays unreachable | The workflow, around the decision step |
| Limits in code on what the model may accept by itself | The decision step, after the model answers |
| Undoing an action, and several actions in a row | The workflow, after the action step, each action with a key of its own |
| Starting a request again after its run failed | `start_run`, which refuses an id whose run Temporal still keeps |
| Changing the workflow's code while runs are waiting | Temporal's versioning, in `request_workflow.py` |
| A production Temporal: a cluster or Temporal Cloud, TLS, namespaces | `connect` and the settings |
| Metrics, tracing and the model's cost | The worker and the decision model |
| Encrypting what Temporal stores | The client's and the worker's data converter |

## Areas

- Workflow: the modules, the types, the functions, the rules the tests check, the
  refund example and the demonstration. `docs/spec/workflow.md`.
