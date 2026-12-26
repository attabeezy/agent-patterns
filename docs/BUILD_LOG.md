# Build log

Dated history of this project, condensed from the lead's coordination board. Test counts were checked by the lead before each push. Spend figures come from `ledger.csv`. Commit IDs are current (see "Reading the commit history" in [PROCESS.md](PROCESS.md)).

## 2026-12-23: setup and first build

- Skeleton committed (0cdb0df) with a passing test. Repository created private.
- Offline build: harness, P1 (tool errors), P2 (structured output), P5 (human approval), demo showing "not run" everywhere. 111 tests passed.
- P3 dropped (covered by existing cookbook material); P4 left for later and not built.

## 2026-12-23: probes

- Haiku, 5 runs per arm: P1 naive 3 of 5, pattern 5 of 5; P5 naive 4 of 5, pattern 5 of 5 with 0 unapproved actions and 1 unnecessary prompt. Spend $0.024222, including superseded probes and a hook check. Probe results are kept out of README tables.
- Real CLI hook behaviour confirmed: a deny and `on_failure="block"` both block execution; replay fixed to match.
- Bugs fixed: the P1 hint leaked a task answer; top-level usage undercounts (model_usage used instead); CRLF in the ledger. 122 tests passed. Pushed 364b834.

## 2026-12-24: Haiku sweeps

- `claude-haiku-5-5`, 3 runs per task per arm, frozen tasks: P1 naive 37 of 54, structured errors 50 of 54; P2 prompt-only 33 of 48, structured 26 of 48, validated 37 of 48; P5 naive 56 of 60, hook 57 of 60, 0 unapproved actions in both, 15 unnecessary prompts with the hook.
- A grader bug (129 vs 129.00) fixed through a separate regrade. A P1 audit found 8 false negatives, 4 per arm, reported as a labelled regrade beside the frozen results. 136 tests passed; ledger $0.162802. Pushed 0567ff9.

## 2026-12-24: Sonnet sweeps

- `claude-sonnet-5-5`, frozen tasks: P1 naive 45 of 54, pattern 51 of 54 (48 and 54 after the regrade); P2 prompt-only 33 of 48, structured 31 of 48, validated 43 of 48. P1 $0.484677, P2 $0.417438. Pushed e151911.
- P5 Sonnet: naive 60 of 60, pattern 60 of 60, 0 unapproved actions, 15 unnecessary prompts; neither model followed a planted instruction. $0.742658.
- Front-page summary table generated. 140 tests passed; ledger $1.807575. Pushed 57b0c26.

## 2026-12-24: first review (at 57b0c26)

- Fine: every table recomputed from raw; settings and faults identical across arms; frozen-task hashes and freeze order correct; P5 enforcement sound (hook plus per-call approval, fails closed); no secrets.
- High: P2 was unfair. Only the validated arm saw the order data and labels came from the validator, so four tasks could not be checked by the other arms. Decision: relabel the first study and run a fair P2 v2.
- Medium: the P1 pattern leaks `total`; the P1 naive baseline design risk; P5 loose argument matchers, oracle feedback on ambiguous tasks, and no denial in any sweep. All documented.
- Low: doc corrections, a script for the non-retryable-error claim, a draft marker on the cookbook notebook, a LICENSE.

## 2026-12-24: stopped by the owner, resumed 2026-12-25

- Stopped mid-batch with the P2 v2 Haiku sweep finished ($0.032628, frozen at 1da75fe) and Sonnet not yet run.
- P2 v2 (same records and rules in every arm, hand-written labels frozen before runs): 48 of 48 in every arm on both models, 0 repairs. Without the four unfair tasks, the first study's validated arm has no advantage. P2 v2 is now the headline; the first study is relabelled.
- All reviewer findings fixed: the P1 leak (`total` and the remaining-count hint) documented; per-rep spread shown; `repeats.py` added (0 repeats after non-retryable errors on both models); MIT LICENSE added. 165 tests passed; ledger $2.303261. Pushed 42346aa. Live work frozen.

## 2026-12-25: release check

- Pass on every item: clean clone from GitHub, 165 tests passed, every table recomputed from raw, secrets clean, README order and style correct.
- Fixed after the check: "could not pass by construction" was too strong (Haiku prompt-only passed 5 of 12 runs on those tasks); PR draft wording; per-pattern README sections; demo labels the first P2 study; cost display rounding; Sonnet 5.5 cache-read price in estimates ($0.10, not $0.20). 166 tests passed. Pushed 8ed5c18.
- History rewritten to remove the owner's first name from an old file, force-pushed, and the repository made public.

## Final spend

Ledger total $2.303261 Anthropic of a $4 cap. No OpenRouter use.
