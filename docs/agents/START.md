# Starting your own workflow from this template

Follow these steps once, in order, in a repo that was started from
`hitl-agentic-workflow-template`. The last step deletes this file. In the template's own
repo, skip this file.

Change no code until step 3 is agreed. Ask the questions a few at a time and wait for
the answers.

## 1. Ask about the use

- What the workflow is for: what a request is, who sends it, and what the action on
  the outside system is.
- Its name, as it is written in a title, and whether the repo is public or private.
- The policy the model applies, and which requests it should send to a person.
- Who decides the requests sent to a person, how they will see them, and how long a
  request may wait for them. The template waits 72 hours.
- Which model decides: one at OpenAI, one behind a server that speaks the same
  interface, such as a gateway, or one from another provider.
- How requests and decisions come in: the commands, or another system or a screen.
- Whether the outside system takes a key that makes a repeated action do nothing.
- Where Temporal runs: the local development server, a cluster of the company's, or
  Temporal Cloud.
- How a change reaches `main` and whether `ai-code-review` reviews each change, as
  `docs/agents/REVIEW.md` describes.

## 2. Run the example as it is

Follow "Run the example" in `README.md` and run the demonstration under "Stop the
processes in the middle of a run". Do not go on until the three sample requests end
as the README's table says and the demonstration prints five PASS lines. This shows
the person what they start from: a request the model decides alone, one that waits for
a person, and a run that goes on after its processes stop.

If the person will use a model at OpenAI or behind a gateway, ask them to fill in
`.env` as "A real model" describes, and run the three samples again with it. Do not
ask for a key in the conversation.

## 3. Agree what changes

Compare the answers with what is built. `docs/SPEC.md` lists what is built and, under
"Not built, and where each attaches", what is left out. The table below covers the
common cases.

| The answer | What it needs |
|---|---|
| Requests of one kind, one action, a model that speaks the OpenAI interface, requests and decisions through the commands, and Temporal's development server | A use case of the person's own, as "Put in a use case of your own" in `README.md` describes. No change in `hitl_workflow/` |
| A different time the request waits for a person | `HITL_PERSON_TIME_LIMIT_SECONDS` only |
| A model from another provider | A new implementation of `DecisionModel`, chosen in `build_decision_model` in `hitl_workflow/run_worker.py` |
| An outside system that takes no key against repeats | The person's `OutsideAction` keeps the keys it has used, as the example's ledger does |
| A screen, an HTTP interface, notifications, reminders, a second reviewer or sign-in | The matching rows of the "Not built" table |
| A cluster or Temporal Cloud | The "A production Temporal" row of the "Not built" table |
| Deployment | A container for the worker. The template builds none |

Show the person the list of what their answers need, in the order you would build it,
and say what stays as it is. Wait for the person to agree to the list.

## 4. Make the repo the person's own

- `README.md`: replace the title and the opening with the workflow's own name and use.
  Remove "Make it your own" and "What was run", which records the template's own runs.
  Keep the sections on running the example, the demonstration and putting in a use
  case.
- `AGENTS.md`: under the first line, add the line "Started from
  [hitl-agentic-workflow-template](https://github.com/abhydesai/hitl-agentic-workflow-template),
  version" followed by the newest version in the template's `CHANGELOG.md`. Write the
  answers on the way of working under "Before the merge" and "Commits and pushes".
- `docs/SPEC.md`: rewrite "What the app does" for this workflow. Keep the rest, and
  update it in each change that alters how the workflow works.
- `docs/DECISIONS.md`: keep it. Its entries say why the workflow works as it does. Add
  an entry for each choice made in step 3, with what was turned down.
- `CHANGELOG.md`: replace its entries with one line that names the template version the
  project started from.
- `pyproject.toml`: set `name`, `description` and `version`.
- `.env.example`: add the name of each new variable.
- `refund_example/`: keep it. The tests and the demonstration run on it. The person's
  use case goes in a folder beside it.
- `LICENSE`: keep the template's MIT text, which asks to stay with a copy of the
  template. If the person names a license for their own work, add it beside it.

## 5. Plan the first change and delete this file

If step 3 named anything to build, create the file for the first piece of work in
`docs/work/`, as `docs/work/README.md` describes. Then delete this file and the
"Starting your own workflow" section of `AGENTS.md`.

Run `npm run check`, then ask the person to commit and push. Wait until the `check` job
has passed on GitHub.
