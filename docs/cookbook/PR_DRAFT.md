# Cookbook contribution draft (not submitted)

Draft only. Nothing has been opened on anthropics/claude-cookbooks. The repository owner decides whether
to open an issue first and then a pull request.

## Before submitting

1. Re-check open PRs and issues for overlap (last checked 2026-12-23, see docs/OVERLAP.md;
   closest is #730, which retries Claude API calls, not tool results).
2. The notebook links to github.com/attabeezy/agent-patterns for the measured results. That
   repo is private; make it public first or remove the link.
3. Fork, branch `<name>/tool-errors-recovery`, copy the notebook to
   `tool_use/tool_errors_agents_can_recover_from.ipynb`, add the registry and authors entries
   below, run `uv run ruff check --fix`, `uv run ruff format`,
   `uv run python scripts/validate_notebooks.py`, then execute the notebook top to bottom so
   the committed outputs are real (CONTRIBUTING.md keeps outputs in the repo). About 12 short
   Haiku runs, under one cent.
4. Check the result paragraphs in the notebook still match the executed outputs.

## registry.yaml entry

```yaml
- title: Write tool errors an agent can recover from
  description: Compare raw exception text with structured tool errors (cause, retryable,
    what to change) under deterministic faults, and measure how often the agent recovers.
  path: tool_use/tool_errors_agents_can_recover_from.ipynb
  authors:
  - <github-handle>
  date: '<submission date>'
  categories:
  - Tools
  - Agent Patterns
```

## Optional issue text

Title: Proposal: notebook on tool error messages an agent can recover from

> Agent code usually returns tool failures as raw exception text. In a 108-run comparison on
> Haiku 5.5 with deterministic faults, returning cause, retryable and what to change raised
> task success from 37 of 54 to 50 of 54 at the same cost. Of the 17 naive failures, 4 were
> grader false negatives; the other 13 were all giving up after a timeout, a 429 or an
> unhelpful `KeyError`. I would like to contribute a
> focused notebook (Agent SDK, in-process tools, no external services) that shows the pattern
> and the fault injection. Existing notebooks return `f"Error: {e}"` from tools; #730 covers
> retrying API calls, not tool results. Would this fit under `tool_use/`?

## Pull request text

Title: `feat(tool_use): add tool errors an agent can recover from`

### What

A notebook that returns the same tool failures two ways, raw exception text and structured
errors (cause, retryable, what to change), using deterministic fault injection (timeout,
malformed input, not found, partial results) in in-process Agent SDK tools. It runs both
versions on six tasks and reports what changed.

### Why

Most tool examples return `f"Error: {e}"`. With that text the model cannot tell a bad input
from a missing record from a short outage. In a larger run of the same setup (18 tasks, 3 runs
each per arm, Haiku 5.5), structured errors raised task success from 37 of 54 to 50 of 54 at
equal cost. Of the 17 naive failures, 4 were grader false negatives (correct answers worded
differently, audited by the builder agent, Claude, not a human). Each of the other 13 was the
agent giving up: telling the user to try later after a timeout or 429, or concluding that a
product did not exist after `KeyError: '42'`. One flaw: the measured pattern arm's
`list_orders` result carried the order total, the answer to one task; the naive arm passed that
task in every run anyway, and the notebook leaves the total out.

### How to test

```bash
uv run jupyter nbconvert --to notebook --execute \
  tool_use/tool_errors_agents_can_recover_from.ipynb \
  --ExecutePreprocessor.kernel_name=python3 --output test_output.ipynb
```

Requires `ANTHROPIC_API_KEY`. Twelve short runs on `claude-haiku-5-5`.

### Notes

- One concept: the content of tool error results. Retry policies for API calls are out of
  scope (see #730).
- Uses `claude-haiku-5-5`, a custom system prompt, only the notebook's own tools, and sets
  `max_turns` and `max_budget_usd` on every run.
- Limitation stated in the notebook: one run per task is an anecdote; the measured numbers come
  from the larger run.
