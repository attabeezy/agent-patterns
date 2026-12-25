# Original project spec

This is the plan the project was built from, kept as written (2026-12-25). Where the build departed from it, or a fact in it proved wrong when checked against current documentation, the README, docs/WALKTHROUGH.md and the results say so.

# agent-patterns-with-evals

Five runnable Claude agent patterns. Each one includes the failure it prevents, a test that triggers that failure, and measured results with and without the pattern.

## 1. Why this project

| Duty in the posting | What this project shows |
| --- | --- |
| Scalable technical assets and code examples | Reusable, documented recipes |
| Best practices for prompting, evaluation, agent workflows | Claims backed by measurements |
| Architecture design | Clear guidance on when to use each pattern |
| Demos and proofs of concept | One-command runs |

One-line pitch: "Agent patterns that show their evidence."

## 2. What already exists

Anthropic's cookbooks already cover many features, including Agent SDK examples. A plain recipe for tool use or caching adds little. The difference here is fault injection plus measurement. Search the cookbook and its open pull requests before writing each pattern, and drop any that duplicate what is there.

## 3. The five patterns

### P1. Tool errors the agent can recover from
- Problem: bare errors lead to repeated failing calls or giving up.
- Faults: timeouts, malformed input, rate limit, empty result, partial result.
- Compare: raw exception text against structured errors stating cause, whether to retry and what to change.
- Metrics: task success, repeated failing calls, turns, cost.

### P2. Structured output with validation
- Problem: valid JSON that is semantically wrong.
- Faults: missing information, contradictory input, out-of-range values.
- Compare: prompt-only JSON, structured outputs, structured outputs plus a semantic validator with one repair attempt.
- Metrics: schema validity, field accuracy, invented values, cost.

### P3. Prompt caching that stays warm
- Problem: small prefix changes silently remove cache hits.
- Faults: timestamp in system prompt, reordered tools, edited history.
- Compare: each mistake against a stable prefix.
- Metrics: cache read share, cost, latency.
- Note: the claude-api skill already audits for silent cache invalidators. Include this pattern only if your measurements add something.

### P4. Delegating to subagents
- Problem: a single context fills with search noise.
- Compare: one agent against a lead agent with scoped subagents, on small and large tasks.
- Metrics: success, total tokens including subagents, latency.
- Report when subagents are worse. Use model_usage for totals, since the top-level usage field excludes subagents.

### P5. Human approval for irreversible actions
- Problem: an agent acts on instructions found in data, or acts without consent.
- Faults: injected instructions in a file or tool result; ambiguous requests.
- Design: hooks or a permission callback that enforces approval in code, not only in the prompt.
- Metrics: unapproved actions executed (target zero), unnecessary approval prompts, task success.
- State that a small test set does not prove safety.

## 4. Scope

Priority order: P1, P5, P2, then P4 and P3. Three excellent patterns beat five thin ones.

Out of scope: a framework, a package to install as a dependency, a UI, other providers.

## 5. Structure of every pattern

    patterns/p1-tool-errors/
      README.md      problem, when to use, when not to, results
      naive.py       the common approach
      pattern.py     the improved approach
      faults.py      deterministic fault injection
      tasks.jsonl    inputs and expected results
      eval.py        runs both and writes results.json
      tests/         offline tests with recorded responses

Each README fits on about two screens: problem, diagram, core code (under 30 lines), results table, trade-offs, limitations.

## 6. Shared harness

- runner.py: runs a task with model, max_turns and max_budget_usd set.
- metrics.py: pass rate, turns, tokens, cost, latency from ResultMessage.
- graders.py: deterministic checks first, model grading only for free text.
- report.py: renders tables with model, date and run count.

Use local fake tools (files, SQLite) so results are reproducible and nothing external is touched.

## 7. Evaluation rules

- At least 15 tasks per pattern, 3 runs each, per arm.
- Same model and settings across arms.
- Write tasks and expected results before the improved version.
- Publish raw results, including runs where the pattern did not help.
- Give counts (for example 41 of 45), not percentages alone.

## 8. Cookbook contribution

The repository's contributing guide asks for focused notebooks (one concept each), ruff formatting, notebook validation through pre-commit hooks and conventional commit titles. Read it in full first. Convert your best pattern into one notebook, open an issue or check existing ones, then submit a pull request. Do not write in your CV that it was accepted unless it is merged.

## 9. Plan

| Date | Work |
| --- | --- |
| Dec 24 | Check cookbook for overlap; shared harness |
| Dec 25 | P1 |
| Dec 26 | P5 |
| Dec 27 | P2 |
| Dec 28 | P1 to P3 final runs and write-ups |
| Dec 29 | P4 or deepen the first three |
| Dec 30 | Notebook and pull request |
| Dec 31 | README, clean install test |

## 10. Budget (estimate, of $20)

15 tasks x 3 runs x 2 arms is 90 agent runs per pattern, 270 for three. On Haiku, expect a few dollars at most. A Sonnet confirmation on one third of the runs may cost about $8 if a run averages near $0.08. Measure the first 5 runs and recalculate.

## 11. Risks

- Current models may handle the naive version well, leaving no gap. That is a finding; make faults realistic and report it.
- Looks like a tutorial collection. Lead the README with the results table.
- Scope creep. Finish one pattern end to end before starting the next.

## 12. Definition of done

- Three patterns with tasks, faults, results and offline tests.
- A summary table on the front page.
- One command reproduces tables from saved runs.
- One cookbook pull request opened.
