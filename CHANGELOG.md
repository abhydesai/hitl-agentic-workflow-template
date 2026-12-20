# Changelog

What changed in each version of the template, for someone who started from an earlier
one. Add an entry when a change is one a user of the template would notice.

A version is named by its date and is a git tag of the same name. A second version on
the same day adds a number, as in `2026-12-04.1`.

## Unreleased

- A code of conduct, a contributing guide, a security policy, issue forms and a pull
  request template, from agent-repo-template 2026-12-13.

## 2026-12-06

The first version. It holds everything `docs/SPEC.md` describes:

- The workflow and its client: the model's decision, the wait for a person, the action,
  and the time limit, on Temporal.
- The refund example in `refund_example/`: a policy, three sample requests, the stand-in
  model's answers and a local payment ledger.
- The commands `worker`, `start`, `decide` and `status`, run with the example as
  `python -m refund_example`.
- A real model through the OpenAI SDK, chosen with `HITL_MODEL=openai`.
- `python -m refund_example demo`, which stops the processes in the middle of two runs
  and ends with a pass or fail line per claim.
- `docs/agents/START.md`, the steps a coding agent follows once to make a repo started
  from the template the person's own.
