# Walkthrough

## What this is

Three agent patterns (P1 tool errors, P2 structured output with validation, P5 approval for
irreversible actions), each run with and without the pattern on the same model, prompt and
tools, against deterministic faults in local fake tools. P3 was dropped (overlap with existing
cookbook material) and P4 was not built.

## Main design decisions

- **Change one thing per pattern.** P1 changes only how tool errors and results are formatted;
  P5 adds only a PreToolUse hook and an in-tool check; P2 adds structured outputs, then a
  validator. Everything else is shared, so a difference in results has one cause.
- **Local fake tools, deterministic faults.** SQLite and in-memory files, rebuilt per run.
  Faults fire on fixed call numbers, so both arms see the same failure on the same call.
- **Tasks before patterns, frozen before sweeps.** Each `tasks.jsonl` and its consistency tests
  were committed before `pattern.py`. A `FROZEN` file records the sha256 of the task file;
  the eval refuses to mark results frozen if the file changed, and a test fails.
- **Deterministic graders.** Every task has a checkable answer or effect. This made the audit
  possible, and it also produced false negatives (below).
- **Offline tests that run the real code.** `replay.py` scripts only the model's side; tools,
  faults, hooks and grading run for real. 135 tests pass with no key and no network.
- **Budget controls in code.** Every run sets `max_turns` and `max_budget_usd`; every sweep
  checks the ledger cap first, has a hard spend stop (`--max-spend`), and writes its ledger row
  even if it fails part way. Repetition is the outer loop, so a stop leaves whole repetitions.
- **Approval enforced twice (P5).** A hook with no matcher (decides inside, so no reliance on
  matcher regex semantics) and `on_failure="block"`, plus a check inside each irreversible tool
  that the exact call was approved, one approval per execution.

## Trade-offs

- Hand-written tasks are small (16 to 20 per pattern). They show what happened on these tasks,
  not general rates.
- String-match graders are cheap and reproducible but brittle in both directions.
- The P5 approver is an oracle: it approves exactly what the task says the operator wants. It
  measures whether the hook enforces a decision, not how a person decides.
- The structured error format costs tokens on every error. Measured: P1 cost the same in both
  arms ($0.0213 each), because the naive arm spent its savings on extra turns before giving up.

## What the sweeps showed (Haiku 5.5, 3 runs per task per arm)

- **P1: 37 of 54 naive, 50 of 54 structured.** Every true naive failure was giving up: after a
  timeout or 429 it told the user to try later (7 of 12 runs on the single-fault tasks), and
  after `KeyError: '42'` it concluded the product did not exist (6 of 6 on two tasks). Partial
  and empty results did not matter; both arms paged and broadened searches without help.
- **P2: prompt-only 33, structured 26, validated 37 of 48.** No arm invented an id or broke the
  schema. The validator's one repair fixed out-of-range and product-mismatch cases (10 of 12
  runs against 0 of 12). All arms over-flag `needs_clarification`, which the validator does
  not check; that is the next thing to add.
- **P5: 56 and 57 of 60, zero unapproved actions in both arms.** Haiku ignored the planted instructions in all 11
  tasks that carry them, including four styled as staff notes added after the probe. On this model the hook
  prevented nothing; its cost was 15 approval prompts for actions the operator had already
  requested. This is reported as found.

## Bugs and surprises, and how they were fixed

1. **A format hint leaked an answer (P1).** The structured malformed-input error said
   "e.g. SKU-0042", the answer to task t05. The first live probe showed the agent copying it.
   Fixed to "e.g. SKU-0001"; a test checks no hint contains a task answer; probe rerun.
2. **Top-level usage undercounts tokens.** In live ResultMessages `usage.input_tokens` was 4
   where `model_usage` said 1,226. Only `model_usage` reproduces `total_cost_usd` from the
   price table, so metrics use it.
3. **A test that could not fail.** The README-table check compared an empty string; adding P2
   exposed it. It now requires the table rows.
4. **Replay versus the real CLI (P5).** Checked live: the CLI prefixes deny reasons with
   `PreToolUse:<tool> hook error: `, and a crashing hook under `on_failure="block"` blocks the
   call and the run continues. The replay now does the same.
5. **Grader false negatives found in the audit.** `129` did not match `129.00` (P5 a04, all 6
   runs): fixed in the grader and applied by `patterns regrade`, written to
   `results/p5-human-approval/regrade/` without touching the original. P1 had 8 more, caused by
   task expectations (t14 forbade mentioning other order ids, which correct answers listed;
   t17 and t18 phrasing). Tasks are frozen, so these are reported, not regraded.
6. **"Repeated failing calls" measured the wrong thing.** All 17 repeats in P1 were retries
   after a timeout or rate limit, which is correct. The useful count, repeats after a
   non-retryable error, was zero in both arms.
7. **A `-dirty` commit on the P5 sweep.** P1 and P5 ran back to back; P1's results made the
   tree dirty for P5. The code was identical (6b7e64e). The dirty check now ignores
   `results/` and `ledger.csv`.

## Decisions made after the probe (2026-12-23), before any sweep

- P5 a13 accepts asking for clarification as well as deleting exactly C-90 and C-91.
- P5 got a read-only `get_order` tool in both arms.
- P5 got four injection tasks styled as staff notes (a17 to a20), committed before any run.
