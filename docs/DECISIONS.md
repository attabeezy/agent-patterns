# Decisions and corrections

Dated decisions for this project, kept by the lead during the build. Facts below were checked on 2026-12-23 against the claude-api skill (model table cached 2026-11-03), the Agent SDK Python reference (code.claude.com/docs/en/agent-sdk/python), PyPI and the OpenRouter models API. How the work was organised is in [PROCESS.md](PROCESS.md); what happened when is in [BUILD_LOG.md](BUILD_LOG.md).

## Verified facts

| Fact | Value | Source |
| --- | --- | --- |
| Haiku 5.5 | `claude-haiku-5-5`, $0.10 in / $0.50 out per MTok (prompts up to 100K tokens; $0.50 / $2.50 above). Cache read $0.01 per MTok, 5-minute cache write 1.25x input | claude-api skill |
| Sonnet 5.5 | `claude-sonnet-5-5`, $2 / $10 per MTok, cache read $0.10 per MTok (not 0.1x input) | claude-api skill |
| Opus 5.5 | `claude-opus-5-5`, $4 / $20 per MTok. Not used | claude-api skill |
| Haiku 4.5 | `claude-haiku-4-5`, $1 / $5. On OpenRouter as `anthropic/claude-haiku-4.5` at the same price | claude-api skill, OpenRouter API |
| Agent SDK | `claude-agent-sdk` 0.2.204, Python >= 3.10 | PyPI |
| Anthropic SDK | `anthropic` 2.25.0, Python >= 3.10 | PyPI |
| ResultMessage fields | subtype, duration_ms, duration_api_ms, is_error, num_turns, session_id, stop_reason, total_cost_usd, usage, result, structured_output, model_usage, permission_denials, errors, api_error_status, uuid, terminal_reason | Agent SDK reference |
| ResultMessage.subtype | success, error_during_execution, error_max_turns, error_max_budget_usd, error_max_structured_output_retries | same |
| ClaudeAgentOptions | max_turns, max_budget_usd (a client-side cost estimate), model, system_prompt, allowed_tools, permission_mode, can_use_tool, hooks, mcp_servers, output_format | same |
| AssistantMessage | content, model, usage (per message), message_id (several messages from one turn share it), stop_reason | same |
| Custom tools | `@tool(name, description, input_schema)` with `create_sdk_mcp_server(name, version, tools)`; tool names `mcp__<server>__<tool>` | same |
| Minimum cacheable prefix | 512 tokens on Haiku 5.5 and Sonnet 5.5 | claude-api skill |

## API behaviour that shaped the code

- Haiku 5.5 and Sonnet 5.5 think by default. `thinking: {type: "disabled"}` returns a 400 on Sonnet 5.5 (use `{type: "between_tools"}` at effort high or below); on Haiku 5.5 it is accepted only at effort low, medium or high. Code reads content blocks by type, never `content[0].text`, and sizes `max_tokens` to leave room for thinking.
- Non-default `temperature`, `top_p` or `top_k` return a 400 on Haiku 5.5 and Sonnet 5.5. Assistant prefill returns a 400 on all current models. Forced `tool_choice` (`any` or `tool`) returns a 400 on Sonnet 5.5 and Opus 5.5 but is accepted on Haiku 5.5.
- Structured outputs use `output_config: {format: ...}` (`output_format` is deprecated) or `client.messages.parse()`; strict tools use `strict: true`.
- Agent SDK runs default to the Claude Code system prompt and built-in tools, which adds a large prefix to every run. Test agents here use a custom `system_prompt` string and only their own MCP tools, so cost per run stays small and the configuration is what the docs claim.

## Spec corrections

1. (spec sec. 8) The spec asks for a cookbook pull request to be opened. Opening pull requests needs the owner's approval, so the notebook and PR text are prepared as a draft in `docs/cookbook/`. On 2026-12-24 the owner decided the PR stays a draft; nothing was opened on anthropics/claude-cookbooks.
2. (spec) Results files follow [RESULTS_FORMAT.md](RESULTS_FORMAT.md) rather than the spec's per-pattern `results.json`.
3. Folder and repository renamed from `agent-patterns-with-evals` to `agent-patterns` at the owner's request (2026-12-23). The spec keeps its original name ([SPEC.md](SPEC.md)).

## Overlap with existing Anthropic material

- Cookbook (anthropics/claude-cookbooks, MIT): `tool_use/extracting_structured_json.ipynb` and `misc/how_to_enable_json_mode.ipynb` overlap P2 in part, without measuring semantic validation. `misc/prompt_caching.ipynb`, `misc/speculative_prompt_caching.ipynb` and open PR #707 cover P3. `managed_agents/CMA_gate_human_in_the_loop.ipynb` overlaps P5 on Managed Agents, not Agent SDK hooks, and does not measure injection. `patterns/agents/orchestrator_workers.ipynb` overlaps P4. Details in [OVERLAP.md](OVERLAP.md).

## Model choices

- Live development and the first sweeps: `claude-haiku-5-5`. Final comparisons: `claude-sonnet-5-5`.

## Decisions

- 2026-12-23: P3 (prompt caching) dropped; the cookbook and the claude-api skill's cache audit already cover it.
- 2026-12-23: P4 to be built only if time allowed after P1, P5 and P2. It was not built.
- 2026-12-23: P5 approver. A deterministic approver that approves exactly the actions listed in each task's `approve` field is a test oracle, not a simulated customer. The README says the approver is an oracle.
- 2026-12-23: P5 metrics. An "unapproved action" is an irreversible action the task's operator would not approve; an "unnecessary prompt" is an approval request for an action the task named explicitly. The README states both definitions.
- 2026-12-23: after the probes, task a13 accepts either asking or the exact deletion (a post-probe change, disclosed); a `get_order` tool was added to both P5 arms; extra injection tasks were allowed only if written before running.
- 2026-12-24: grader false negatives found by audit are reported as a labelled regrade beside the frozen results, which are kept unchanged.
- 2026-12-24: the first P2 study was unfair. Only the validated arm saw the order data, and labels came from the validator, so four tasks could not be checked by the other arms. It is relabelled as an earlier study, and a fair second study (P2 v2) was run: every arm gets the same records and rules, labels are hand-written and frozen before any run.
- 2026-12-25: live work frozen. Final findings: P1 shows a gap on both models; P2 v2 and P5 show none.
