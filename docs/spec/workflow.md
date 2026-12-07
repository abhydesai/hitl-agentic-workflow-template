# Workflow

The modules, the types, the functions and the rules the tests check, then the refund
example and the demonstration. `docs/SPEC.md` has the overview.

## Modules

`hitl_workflow/` is the general code. No file in it names the example's domain or
imports the example.

| Module | What it holds |
|---|---|
| `request_types.py` | The dataclasses and the enums. Standard library only |
| `swap_points.py` | The `DecisionModel` and `OutsideAction` protocols, `UseCase`, and the two errors a step is not tried again for |
| `read_model_answer.py` | Turns the text a model returned into a `ModelDecision` |
| `fixed_answer_model.py` | The stand-in model: fixed answers, and a record of each call |
| `openai_decision_model.py` | The adapter for a real model, on the OpenAI SDK |
| `request_activities.py` | The two steps Temporal records, built from the two swap points |
| `request_workflow.py` | The workflow, with one update and one query |
| `run_client.py` | Start a run, send a person's decision, read a run |
| `settings.py` | The environment, read into one frozen dataclass |
| `run_worker.py` | Builds the decision model the settings name and runs the worker |
| `command_line.py` | The commands `worker`, `start`, `decide` and `status`, given a use case |

`refund_example/` is the only code about a domain.

| File | What it holds |
|---|---|
| `refund_policy.md` | The policy the model reads |
| `sample_requests/` | Three requests as JSON files, one per decision of the model |
| `fixed_answers.json` | The stand-in model's answer for each sample request |
| `local_payment_ledger.py` | The `OutsideAction` stand-in: a SQLite file of payments |
| `use_case.py` | `build_use_case`, which puts the four together |
| `demonstration.py` | The `demo` command: both stops on a server of its own, and a line per claim |
| `__main__.py` | Runs the commands with this use case: `python -m refund_example`; `demo` runs the demonstration |

Workflow code must be deterministic, so `request_workflow.py` imports only the standard
library, Temporal and `request_types.py`. The models, the ledger and the settings are
imported by the steps and the worker, never by the workflow.

## Types

```python
class ModelRoute(StrEnum):
    REJECT = "reject"
    ACCEPT = "accept"
    ASK_PERSON = "ask_person"


class PersonVerdict(StrEnum):
    ACCEPT = "accept"
    DECLINE = "decline"


class Stage(StrEnum):
    DECIDING
    WAITING_FOR_PERSON
    ACTING
    CLOSED


class Outcome(StrEnum):
    REJECTED
    DECLINED
    EXPIRED
    ACTION_DONE


@dataclass(frozen=True)
class Request:
    request_id: str  # given by the caller, one per request
    text: str  # what the model reads
    action_payload: dict[str, Any]  # what the action reads; JSON values only


@dataclass(frozen=True)
class RunInput:
    request: Request
    policy_text: str
    person_time_limit_seconds: int


@dataclass(frozen=True)
class ModelDecision:
    route: ModelRoute
    reason: str


@dataclass(frozen=True)
class PersonDecision:
    verdict: PersonVerdict
    decided_by: str


@dataclass(frozen=True)
class ActionReceipt:
    reference: str
    idempotency_key: str


@dataclass(frozen=True)
class RunView:
    request_id: str
    stage: Stage
    model_decision: ModelDecision | None
    person_decision: PersonDecision | None
    outcome: Outcome | None
    action_receipt: ActionReceipt | None
```

The model is sent the request's id, its text and the policy. It is not sent the action
payload.

## Swap points

```python
class DecisionModel(Protocol):
    async def decide(
        self, *, request_id: str, request_text: str, policy_text: str
    ) -> ModelDecision: ...


class OutsideAction(Protocol):
    async def perform(
        self, *, request_id: str, idempotency_key: str, payload: dict[str, Any]
    ) -> ActionReceipt: ...


@dataclass(frozen=True)
class UseCase:
    policy_text: str
    fixed_answers: Mapping[str, ModelDecision]  # by request text
    outside_action: OutsideAction


class ModelNotSetUp(Exception): ...  # the step is not tried again


class ActionRefused(Exception): ...  # the step is not tried again
```

An `OutsideAction` must hold this: a repeat of a key with the same payload returns the
first receipt and does nothing more, and a key used again with another payload raises
`ActionRefused`.

A `DecisionModel` returns one of the three routes or raises. It never turns a failure
into an accept.

A model that answers in text is asked for a JSON object, which `read_model_answer`
reads: `route`, one of `reject`, `accept` and `ask_person`, and `reason`, a text that
is not empty. Any other answer becomes an ask-a-person whose reason says so and shows
the first 200 characters of the answer.

## Functions

```python
# read_model_answer.py
def read_model_answer(answer_text: str) -> ModelDecision

# fixed_answer_model.py
class FixedAnswerModel:  # DecisionModel
    def __init__(self, answers: Mapping[str, ModelDecision], calls_file: Path) -> None
    def calls_for(self, request_id: str) -> int

# openai_decision_model.py
class OpenAIDecisionModel:  # DecisionModel
    def __init__(self, client: AsyncOpenAI, model_name: str) -> None

# request_activities.py
def idempotency_key_for(request_id: str) -> str      # "action-<request_id>"
class RequestActivities:
    def __init__(self, model: DecisionModel, action: OutsideAction) -> None
    async def decide_on_request(self, run_input: RunInput) -> ModelDecision
    async def perform_action(self, request: Request) -> ActionReceipt

# request_workflow.py
class RequestWorkflow:
    async def run(self, run_input: RunInput) -> RunView
    def submit_person_decision(self, decision: PersonDecision) -> RunView   # update
    def validate_person_decision(self, decision: PersonDecision) -> None    # its validator
    def view(self) -> RunView                                               # query

# run_client.py
def workflow_id_for(request_id: str) -> str          # "request-<request_id>"
async def connect(settings: Settings) -> Client
async def start_run(client: Client, settings: Settings, run_input: RunInput) -> str
async def submit_person_decision(
    client: Client, request_id: str, decision: PersonDecision
) -> RunView
async def view_run(client: Client, request_id: str) -> RunView

# settings.py, run_worker.py, command_line.py
def load_settings(environ: Mapping[str, str]) -> Settings
def build_decision_model(settings: Settings, use_case: UseCase) -> DecisionModel
async def run_worker(settings: Settings, use_case: UseCase) -> None
def run_command(arguments: Sequence[str], use_case: UseCase) -> int
def read_request_file(path: Path) -> Request  # request_id, text and action_payload

# refund_example/
def build_use_case(settings: Settings) -> UseCase
class LocalPaymentLedger:  # OutsideAction
    def __init__(
        self, ledger_file: Path, stop_after_payment_for: str | None = None
    ) -> None
    def payments_for(self, idempotency_key: str) -> int
def run_demonstration() -> int  # 0 when every claim passes
async def tries_by_step(client: Client, request_id: str) -> dict[str, int]
```

The commands are `worker`, `start <request file>`, `decide <request id> accept|decline
--by <name>` and `status <request id>`. `decide` and `status` print the run's view as
JSON. A command with no server to reach, one the server refuses, or a read with no
worker running prints the error and returns 1.

The two steps are registered under the names `decide_on_request` and `perform_action`,
so a test can put another function under the same name.

## Settings

Each is an environment variable with a default.

| Variable | Default | What it sets |
|---|---|---|
| `HITL_TEMPORAL_ADDRESS` | `localhost:7233` | Where the Temporal server is |
| `HITL_TASK_QUEUE` | `requests` | The queue the worker reads |
| `HITL_PERSON_TIME_LIMIT_SECONDS` | `259200` | How long a run waits for a person: 72 hours |
| `HITL_MODEL` | `fixed` | `fixed` for the stand-in, `openai` for a real model |
| `HITL_OPENAI_MODEL` | none | The model's name. Read only for `openai` |
| `OPENAI_API_KEY` | none | Read by the OpenAI SDK. Needed only for `openai` |
| `OPENAI_BASE_URL` | none | Read by the OpenAI SDK, to reach another server with the same interface |
| `HITL_LOCAL_FOLDER` | `.local` | Where the stand-ins keep their files |
| `HITL_STOP_AFTER_PAYMENT_FOR` | none | A request id. Read by the refund example, not by `settings.py`. Used only by the demonstration |

## The steps' time limits and retries

| Step | Time limit for one try | Tries | Not tried again for |
|---|---|---|---|
| `decide_on_request` | 120 seconds | At most 3 | `ModelNotSetUp` |
| `perform_action` | 30 seconds | No limit, with a growing pause | `ActionRefused` |

The model's step is limited because each try is paid. So the OpenAI client makes no
retries of its own, and has a timeout of 110 seconds, inside the step's limit. The
SDK's timeout holds for each read, not for the whole call, so a server that keeps
sending slowly can run a call past it; the template does not guard against that. The
action's step is safe to repeat, so it goes on through an outage of the outside
system.

## Rules

Each rule is checked by one test or more. The made-up model and the made-up action in
the tests count their calls. Workflow tests run in Temporal's test environment that
skips time, in the default sandbox.

The model's decision

1. A reject closes the run as `rejected`, and the action is not called.
2. An accept leads to one call of the action, with no wait, and closes the run as
   `action_done` with the receipt.
3. An ask-a-person puts the run in `waiting_for_person`, and the action is not called
   before a person accepts.
4. An answer that is not one of the three becomes an ask-a-person with a reason that
   says so, after one call of the model.
5. A call of the model that fails is tried again, three times at most in all.
   `ModelNotSetUp` gives one try. After the last failure the run fails and the action
   is not called.
6. Once `decide_on_request` has completed, nothing later in the run calls the model
   again: not a new worker, not the person's decision, not a retry of the action.

The person's decision

7. A person's accept is recorded, leads to one call of the action and closes the run
   as `action_done`.
8. A person's decline is recorded and closes the run as `declined`. The action is not
   called.
9. With no decision before the time limit, the run closes as `expired`. The action is
   not called. The test skips the 72 hours.
10. A decision is refused, and changes nothing, in four cases: before the model has
    answered, after a first decision, after the run expired, and on a run the model
    closed itself.
11. `view` gives the stage, both decisions, the outcome and the receipt at each point
    of rules 1 to 3 and 7 to 9, and changes nothing.

The action

12. Every try of `perform_action` passes the key `action-<request_id>`.
13. An action that takes effect and then fails before it returns is tried again. The
    outside system holds one effect, and the run closes with the first receipt.
14. `LocalPaymentLedger`, called twice with one key and one payload, holds one payment
    and returns the same receipt, also from a second instance on the same file.
15. `LocalPaymentLedger`, called with a used key and another payload, raises
    `ActionRefused`.

The run

16. A second start with a request id that has a run, open or closed, is refused, and
    the model is not called for it. A closed run counts while the server keeps it,
    which is the namespace's retention period.
17. The policy's text and the time limit of a run stay as they were at its start when
    the policy file or the environment changes afterwards.
18. A worker replaced by a new one while the run waits, followed by an accept, gives
    one call of the model and one call of the action in all.

The template

19. A use case built inside a test, with another policy and another action, runs
    through the unchanged workflow.
20. No file under `hitl_workflow/` imports `refund_example` or holds a word from a list
    of the example's words: refund, payment, order, ledger.
21. With an empty environment, the settings choose the stand-in model and need no key.
22. `FixedAnswerModel` answers ask-a-person for a request text it has no answer for.
23. `OpenAIDecisionModel` is tested with a made-up client. No test opens a connection
    to a model provider.

## The refund example

A refund request has a text, which the model reads, and a payload, which only the
ledger reads: the order's id, the amount in cents and the currency.

`refund_policy.md` holds one rule for each decision of the model.

| The request | The model's decision |
|---|---|
| The order is older than 90 days | Reject |
| The amount is at most 25.00 and the item arrived damaged or did not arrive | Accept |
| Anything else | Ask a person |

`sample_requests/` holds one request per row, and `fixed_answers.json` holds the
stand-in's answer for each. The stand-in does not read the policy. A real model does.

`LocalPaymentLedger` keeps a SQLite file with one table of payments: the key, a
fingerprint of the payload, the amount and the receipt's reference. Its check for the
key and its insert are one transaction. `FixedAnswerModel` keeps a second SQLite file
with one row per call.

## The demonstration

`python -m refund_example demo`, in `refund_example/demonstration.py`, runs both parts
on the real development server. It starts `temporal server start-dev` on port 7234, with
its database in `.local/demo/`, and the worker, as child processes, and stops each with
SIGTERM. It sends the steps' commands through `run_client.py`, prints one line per step,
and ends with one line per claim, with the expected and actual count and PASS or FAIL.
It returns 0 when every claim passes, else 1.

| Claim | Expected | Read from |
|---|---|---|
| `refund-1003`: calls of the model | 1 | The stand-in model's file |
| `refund-1003`: payments | 1 | The ledger |
| `refund-1002`: payments | 1 | The ledger |
| `refund-1002`: tries of the action step | 2 | The `attempt` of the step's last start in the run's history |
| `refund-1002`: tries of the model step | 1 | The same, for the model's step |

The README also walks a person through the two parts by hand.

Stop during the wait:

1. Start the server with `--db-filename`, start the worker, and start the sample
   request that goes to a person.
2. Stop the worker, and the server too. Start both again.
3. `status` shows the run still waiting, with the model's decision. Send an accept.
4. The stand-in model's file holds one call for the request and the ledger holds one
   payment.

Stop around the action:

1. Start the worker with `HITL_STOP_AFTER_PAYMENT_FOR` set to a request's id, and
   start a sample request that the model accepts.
2. The ledger writes the payment and the worker's process then exits, before the step
   returns. The switch works once for that request: the ledger records that it was
   used.
3. Start the worker again. Temporal runs the step again with the same key.
4. The ledger holds one payment, and Temporal's web view at `http://localhost:8233`
   shows the action step with two tries and the model step with one.

The switch is read only by the example's ledger. The workflow knows nothing of it.

## Checked against temporalio 1.37.0

Temporal's documentation, read on December 5, 2026, did not settle these points. On
December 6 a short program settled each one against `temporalio` 1.37.0, in the
test environment that skips time and on the full local server.

- The time limit on `workflow.wait_condition` is the keyword `timeout`, a `timedelta`
  or a number of seconds. When it passes, the call raises `asyncio.TimeoutError`,
  which is the built-in `TimeoutError`.
- The policy is `id_reuse_policy=WorkflowIDReusePolicy.REJECT_DUPLICATE` on
  `start_workflow`, from `temporalio.common`. A second start of a closed run's id
  raises `WorkflowAlreadyStartedError` from `temporalio.exceptions`, and so does a
  second start of a running run's id, with no further option. A closed run's id is
  refused only while the server keeps the closed run. The server deletes it after the
  namespace's retention period, and the id can then start a new run.
- Both test environments download a server on first use, into the system's temporary
  folder, and use that copy from then on. The environment that skips time takes a test
  server of 66 MB, and the full local server takes the `temporal` tool, 121 MB. So the
  CI workflow downloads the test server in a step of its own, before the tests, from
  the change that adds the first workflow test.
- The environment that skips time moves time forward only while a test awaits a run's
  result, or calls the environment's `sleep`. So rule 9's test awaits the result, and a
  run waiting for 72 hours expires at once. Rule 18's test sends the accept before it
  awaits the result, so the wait does not expire. That test runs the worker it
  replaces with `max_cached_workflows=0`. With the default cache, the server kept the
  run for the stopped worker and did not give it to the new one within 45 seconds.
- The default converter carries the frozen dataclasses unchanged, in the default
  sandbox: a `StrEnum` field comes back as the enum, a nested dataclass as the
  dataclass, `None` as `None`, and a list inside `dict[str, Any]` as a list. This holds
  for the run's input, a step's result, an update's argument and a query's answer.
- A method of a class is registered as a step: the class carries
  `@activity.defn(name="decide_on_request")` on the method, and the worker is given
  the bound method of an instance. The workflow does not import the class, so it calls
  the step by its name, `workflow.execute_activity("decide_on_request", ...,
  result_type=ModelDecision)`, and the result comes back as the dataclass with its
  enum. A function registered under the same name replaces it in a test.
- An update's handler and its validator can both be a plain `def`. An update the
  validator refuses raises `WorkflowUpdateFailedError` from `temporalio.client`, whose
  cause is an `ApplicationError` with the validator's message, and the run is
  unchanged. An update to a closed run raises `RPCError` from `temporalio.service`
  with the status `NOT_FOUND`, and never reaches the validator. So in rule 10 the
  error depends on whether the run is still open: a decision before the model has
  answered, or after a first accept while the action runs, gets
  `WorkflowUpdateFailedError`. A decision after a decline, after the run expired or on
  a run the model closed gets `RPCError`.
- A step whose worker process was killed runs again after its time limit. With a limit
  of 5 seconds and a pause of 1 second between tries, the second try began 6 seconds
  after the first, on the other worker. So in the demonstration the action runs again
  once 30 seconds have passed since its first try began, plus the pause before the next
  try, and not as soon as the worker starts again.

Found while building the workflow's tests: time skips only through the handle that
`start_workflow` returns. `start_run` returns the run's id, so a test that waits out
the time limit skips it with the environment's `sleep`. And one environment shared by
several tests stopped skipping time once a run left by an earlier test, with its
worker gone, reached its timer. So each workflow test starts an environment of its own.

Found on the way: a query needs a running worker to answer it. With no worker, it
fails with `RPCError` once its `rpc_timeout` passes, which the probe set to 15
seconds. So `status` needs the worker running, and `view_run` passes an `rpc_timeout`
of 10 seconds to the query and lets the `RPCError` reach the command, which reports
it.
