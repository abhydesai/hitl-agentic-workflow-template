# Build the template

Status: in progress

## What and why

Build what `docs/SPEC.md` and `docs/spec/workflow.md` describe. Nothing exists yet
beyond the documents and the architecture diagram.

## Spec

`docs/SPEC.md` and `docs/spec/workflow.md`. The rule numbers below are the ones in
`docs/spec/workflow.md`.

## Plan

Each step ends with `npm run check` passing. Each stage is one pull request, with a
review before its merge.

Stage 1

- [ ] 1. Checks, hooks and CI as `docs/agents/CHECKS.md` describes, for the Python half
      only, with the agent hooks for Claude Code. The frontend tools and Playwright
      are left out, in the commands and in CI, and `check:quick` runs the same as
      `check`. Proof: `npm run check` passes on a placeholder module and test, and the
      `check` job passes on GitHub. Then delete `docs/agents/START.md` and "Starting a
      new project" from `AGENTS.md`.
- [ ] 2. Settle each item under "To verify before the workflow is written" in
      `docs/spec/workflow.md` with a short test against `temporalio`, and write the
      answer in its place. Proof: each item has an answer, and the spec is changed
      where an answer goes against it.

Stage 2

- [ ] 3. `request_types.py`, `swap_points.py` and `settings.py`. Proof: rule 21, and a
      setting with a bad value is refused.
- [ ] 4. `read_model_answer.py` and `fixed_answer_model.py`. Proof: rules 4 (the
      reading) and 22.
- [ ] 5. `request_activities.py`. Proof: rule 12, with a made-up model and a made-up
      action.

Stage 3

- [ ] 6. `request_workflow.py` and `run_client.py`, in the test environment that skips
      time. Proof: rules 1 to 3, 4 (through the workflow), 5, 7 to 11, 16 and 17.
- [ ] 7. The restart and the retry. Proof: rules 6, 13 and 18.

Stage 4

- [ ] 8. `refund_example/`: the policy, the three sample requests, the fixed answers,
      `local_payment_ledger.py` with its switch, and `use_case.py`. Proof: rules 14
      and 15, and each sample request reaches the outcome its row of the policy table
      gives.
- [ ] 9. `run_worker.py`, `command_line.py` and `refund_example/__main__.py`. Proof:
      rule 19, and rule 20.
- [ ] 10. `openai_decision_model.py`. Proof: rule 23, for a usable answer, an answer
      that is not one of the three, and a missing key raising `ModelNotSetUp`.

Stage 5

- [ ] 11. `README.md`: how to install the `temporal` tool, start the server and the
      worker, run the three sample requests, and put in a use case of one's own.
- [ ] 12. By the owner or with the owner watching, on the real development server:
      both parts of the demonstration in `docs/spec/workflow.md`. Proof: the counts of
      each part are written in the README under "What was run".

## Open questions

- Whether a real model is run once against the three sample requests before the first
  version, with a key of the owner's.

## Notes for the next session

Step 1 is set up on the branch `set-up-checks-and-ci`, and `npm run check` passes
there. Its proof is not complete: the `check` job has not run on GitHub, and
`docs/agents/START.md` is deleted only after it passes. Step 2 follows.
