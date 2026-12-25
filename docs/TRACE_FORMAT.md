# JSONL trace format (version 1)

One file per run: `runs/<sweep_id>/<run_id>.jsonl`. One JSON object per line. Every line has:

| field | type | notes |
| --- | --- | --- |
| v | int | format version, 1 |
| run_id | str | uuid4 hex or `<task_id>-<config_id>-<rep>` |
| seq | int | 0-based line order within the run |
| ts | str | ISO-8601 UTC |
| type | str | one of `run_start`, `assistant`, `user`, `tool_call`, `tool_result`, `system`, `error`, `result` |

Type-specific fields:

- `run_start`: task_id, config_id, model, max_turns, max_budget_usd, system_prompt_sha256, tools (list of {name, description_sha256}), prompt (the task text), sdk_version.
- `assistant`: message_id, model, stop_reason, usage (as reported, may repeat across messages sharing message_id), text (concatenated text blocks, may be empty), thinking_blocks (count only).
- `tool_call`: message_id, tool_use_id, tool_name, args (object, after redaction), args_sha256 (sha256 of canonical JSON: sort_keys, separators (",", ":")).
- `tool_result`: tool_use_id, is_error, content_chars, content (truncated to 4000 chars, after redaction), content_sha256.
- `user`: text (non-tool user content, if any).
- `system`: subtype, data (small dict).
- `error`: where (sdk, tool, harness), message.
- `result`: everything from ResultMessage: subtype, is_error, num_turns, duration_ms, duration_api_ms, total_cost_usd, usage, model_usage, stop_reason, result (final text), session_id, terminal_reason.

Optional last line `grade`: task_id, passed (bool), grader, detail. Written by the eval runner, never by the agent.

Redaction before write: strings matching `sk-ant-[A-Za-z0-9_-]+`, `sk-or-[A-Za-z0-9_-]+`, `sk-[A-Za-z0-9]{20,}`, `gh[pousr]_[A-Za-z0-9]{20,}`, email addresses, and the user's home path prefix are replaced with `[REDACTED:<kind>]`. A test asserts redaction on a fixture.

Token totals: sum usage once per unique message_id; prefer ResultMessage totals for run-level numbers.
