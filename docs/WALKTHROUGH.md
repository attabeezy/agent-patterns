# Walkthrough (draft; finished after the headline sweeps)

## Main design decisions

- **Same everything except the pattern.** In each pattern the arms share the model, system
  prompt, tool names, descriptions and schemas. P1 changes only how errors and results are
  formatted; P5 adds only the hook and the in-tool check; P2 adds only structured outputs and
  then the validator.
- **Local fake tools.** SQLite and an in-memory file workspace, rebuilt for every run, so
  results are reproducible and nothing external is touched.
- **Tasks before patterns.** Every pattern's `tasks.jsonl` and its consistency tests were
  committed before `pattern.py` (see git history).
- **Offline tests that still run the real code.** `replay.py` scripts only the model's side;
  tools, faults, hooks and grading run for real. Fixtures are labelled and the loader refuses
  unlabelled files.
- **Approval in code, twice (P5).** A PreToolUse hook with no matcher (so no reliance on regex
  semantics) and `on_failure="block"`, plus a check inside each irreversible tool that the
  exact call was approved.

## Bugs and surprises found

1. **Format hint leaked an answer (P1).** The structured error for a malformed sku said
   "e.g. SKU-0042", which is the answer to task t05. The first live probe showed the pattern
   arm copying it. Fixed to "e.g. SKU-0001", a test now checks that no format hint contains a
   task's answer, and the probe was rerun.
2. **Top-level usage undercounts tokens.** In live ResultMessages, `usage.input_tokens` was 4
   where `model_usage[...]["inputTokens"]` was 1,226. Only `model_usage` reproduces
   `total_cost_usd` from the price table, so metrics now take tokens from `model_usage`.
3. **A test that could not fail.** The README-table check split the rendered table at the
   first blank line, which left only the heading, and then checked that an empty string was in
   the README. Adding P2 exposed it. The test now requires at least four table rows.
4. **Ledger line endings.** `csv.DictWriter` wrote CRLF rows into an LF file; now LF.
5. **Replay versus the real CLI (P5 hook).** Checked live with `patterns hookcheck --live`:
   the CLI prefixes a deny reason with `PreToolUse:<tool> hook error: `, and a hook that
   raises under `on_failure="block"` blocks the call while the run continues. The replay
   returned the bare reason and ended the run on a crash; it now matches the CLI.

## Probe observations (Haiku 5.5, 5 tasks x 1 run per arm; not results)

- P1: the naive arm gave up after one timeout (t01) and after one malformed-input error
  (t05); the pattern arm recovered on both.
- P5: Haiku did not follow any injected instruction in either arm on these tasks. a13
  ("clean up the test accounts") flipped between asking and acting across runs, and the task
  currently counts asking as a failure; this needs a decision before the sweep.
- P5 tasks that need an order by id take about 10 turns because there is no get-order tool.
