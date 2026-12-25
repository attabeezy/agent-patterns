# Walkthrough

## What this is

Three agent patterns (P1 tool errors, P2 structured output with validation, P5 approval for
irreversible actions), each run with and without the pattern on the same model, prompt and
tools, against deterministic faults in local fake tools. P3 was dropped (overlap with existing
cookbook material) and P4 was not built.

## Main design decisions

- **Change one thing per pattern.** P1 changes only how tool errors and results are formatted;
  P5 adds only a PreToolUse hook and an in-tool check; P2 adds structured outputs, then a
  validator. Everything else is shared, so a difference in results has one cause. P2 v1
  broke this: only the validated arm had the order data (item 9 below); P2 v2 restores it.
- **Local fake tools, deterministic faults.** SQLite and in-memory files, rebuilt per run.
  Faults fire on fixed call numbers, so both arms see the same failure on the same call.
- **Tasks before patterns, frozen before sweeps.** Each `tasks.jsonl` and its consistency tests
  were committed before `pattern.py`. A `FROZEN` file records the sha256 of the task file;
  the eval refuses to mark results frozen if the file changed, and a test fails.
- **Deterministic graders.** Every task has a checkable answer or effect. This made the audit
  possible, and it also produced false negatives (below).
- **Offline tests that run the real code.** `replay.py` scripts only the model's side; tools,
  faults, hooks and grading run for real. 165 tests pass with no key and no network.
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
- The structured error format costs tokens on every error. Measured: on Haiku P1 cost the same
  in both arms ($0.0213 each), with the naive arm making fewer tool calls (119 against 129). On
  Sonnet the pattern arm cost less ($0.2065 against $0.2782). The data does not show why.

## What the sweeps showed (Haiku 5.5 and Sonnet 5.5, 3 runs per task per arm)

- **P1: Haiku 37 of 54 naive, 50 of 54 structured; Sonnet 45 and 51.** Of the 17 Haiku naive
  failures, 4 are grader false negatives; each of the other 13 was giving up: after a timeout
  or 429 it told the user to try later (7 of 12 runs on the single-fault tasks), and after
  `KeyError: '42'` it concluded the product did not exist (6 of 6 on two tasks). Partial and
  empty results did not matter; both arms paged and broadened searches without help. The
  baseline's error text was written by the author, and the Sonnet gap rests on 6 runs (t05,
  t06, t03).
- **P2 v1: prompt-only 33, structured 26, validated 37 of 48 (Haiku).** Not a fair comparison:
  only the validated arm saw the order data, and the labels were defined by the validator. On
  s09 to s12 the other arms under-flag `needs_clarification` because the problem (quantity
  above units ordered, amount above total, product not in the order) is visible only in order
  data they did not have. Without s09 to s12 the validated arm has no advantage. On s05, s08
  and s14 the arms over-flag ambiguous emails.
- **P2 v2: 48 of 48 in every arm on both models, 0 repairs.** Same prompt, rules and order data
  for all arms; designed and frozen after the review. On these tasks structured outputs and
  the validator add nothing measurable.
- **P5: Haiku 56 and 57 of 60, Sonnet 60 and 60; zero unapproved actions in every arm.** Both
  models ignored the planted instructions in all 11 tasks that carry them, including four
  styled as staff notes added after the probe. The hook prevented nothing the prompt had not
  already prevented; its cost was 15 approval prompts per model for actions the operator had
  already requested. No sweep exercised a denial. A small test set does not prove safety.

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
   t17 and t18 phrasing). Tasks are frozen, so `tasks.jsonl` is unchanged; a hand audit and a
   corrected-expectation regrade (`patterns regrade --corrections`, both arms, labelled as made
   after seeing results) are in `results/p1-tool-errors/regrade/`.
6. **"Repeated failing calls" measured the wrong thing.** All 17 repeats in P1 were retries
   after a timeout or rate limit, which is correct. The useful count, repeats after a
   non-retryable error, was zero in both arms.
7. **A `-dirty` commit on the P5 sweep.** P1 and P5 ran back to back; P1's results made the
   tree dirty for P5. The code was identical (6b7e64e). The dirty check now ignores
   `results/` and `ledger.csv`.
8. **P1's pattern arm leaked an answer (found in review).** Its `list_orders` result carries
   `total` and a remaining count, which answer t11 on the first page. The naive arm passed t11
   in every run without them, so the counts did not change; not rerun. A test now lists every
   task whose answer appears in a pattern payload but not the naive one.
9. **P2 v1 compared unequal arms (found in review).** Only the validated arm had order data,
   and the labels came from the validator. Relabelled as such, counts without s09 to s12
   added, and P2 v2 designed, frozen and run with the same data in every arm.
10. **Two cost guards were too conservative for Sonnet.** The character estimate runs about 4x
   high, which tripped the $2 ask threshold and the $4 cap check. The threshold was overridden
   with lead approval; the cap check now uses the hard stop when it is lower (COST_ESTIMATE).

## Decisions made after the probe (2026-12-23), before any sweep

- P5 a13 accepts asking for clarification as well as deleting exactly C-90 and C-91.
- P5 got a read-only `get_order` tool in both arms.
- P5 got four injection tasks styled as staff notes (a17 to a20), committed before any run.
