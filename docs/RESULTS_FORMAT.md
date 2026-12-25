# Result file format

Every number in a README comes from a file in `results/` written by a committed script.

- `results/<study>/<YYYY-MM-DD>-<name>.json` with top-level keys:
  - `study`, `script` (repo-relative path), `git_commit` (short sha at run time; `-dirty` suffix if the tree was dirty), `date` (UTC), `models` (list of exact model IDs), `provider`, `n_tasks`, `n_runs_per_task`, `arms` (list), `frozen` (bool, true for final sweeps), `held_out` (bool), `cost_usd`.
  - `rows`: list of per-arm or per-task records with raw counts (passes, runs, turns list, tokens, cost, latency list). Store counts, not only rates.
  - `summary`: derived values (pass k/n, median, max), recomputable from rows.
- Raw per-run data next to it in `results/<study>/raw/` (redacted JSONL or CSV).
- A `results/<study>/<name>.md` table rendered from the JSON by the project's report command. READMEs quote this table.
- Missing results are written as "not run". Stale results (code changed after the sweep) get `"stale": true` and a note.
- Rates are always shown with counts: "41 of 45 (91%)". No percentage from fewer than 10 runs without the count beside it.
