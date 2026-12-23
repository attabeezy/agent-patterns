# Overlap check against anthropics/claude-cookbooks

Checked 2026-12-23 with `gh api` against `anthropics/claude-cookbooks` at main
`6456e20168a6041444f863c702f8b742497b27a1` (726 files, 106 notebooks) and all 358 open pull
requests (`gh pr list --state open --limit 2000`). Method: list the tree, download the notebooks
under `tool_use/`, `claude_agent_sdk/`, `managed_agents/`, `patterns/`, `misc/`,
`tool_evaluation/`, `evals/` and `cost_optimization/`, grep them for the mechanisms each pattern
uses (`is_error`, `PreToolUse`, `permissionDecision`, `can_use_tool`, `retryable`, `model_usage`,
`output_config`, `cache_read_input`, prompt injection), and filter open PR titles by keyword.
Re-check open PRs before each pattern's final write-up; this list goes stale.

Base URL below: `https://github.com/anthropics/claude-cookbooks/blob/6456e20/`.

## P1. Tool errors the agent can recover from

What exists:

- `tool_evaluation/tool_evaluation.ipynb`: agents run an eval file against tools; a tool
  exception becomes `f"Error executing tool ...: {e}"` plus a traceback. It asks reviewers to
  comment on errors, but does not compare error formats.
- `tool_use/calculator_tool.ipynb`: returns `f"Error: {e}"` from a tool. Recipe only.
- `claude_agent_sdk/03_The_site_reliability_agent.ipynb`: PreToolUse hooks block bad config
  edits and the agent sees the error. Not about error message design.
- Open PR #730 (`misc/rate_limiting_and_retry.ipynb`,
  https://github.com/anthropics/claude-cookbooks/pull/730): client-side retry with backoff for
  API 429/5xx. That is retrying Claude API calls, not tool results the model reads.

No notebook or open PR measures how the text of a tool error changes agent behaviour.

What this project adds: deterministic fault injection (timeout, malformed input, rate limit,
empty result, partial result) in local tools, and a measured comparison of raw exception text
against structured errors (cause, retryable, what to change) on task success, repeated failing
calls, turns and cost. Keep. Best candidate for the cookbook notebook.

## P5. Human approval for irreversible actions

What exists:

- `managed_agents/CMA_gate_human_in_the_loop.ipynb`: expense approver with `decide()` and
  `escalate()` custom tools on Managed Agents. Calibration of escalation, no injection faults,
  not Agent SDK hooks.
- `claude_agent_sdk/scheduled_repository_reviewer/...ipynb` and
  `claude_agent_sdk/pr_review_crew/pr_review_crew.ipynb`: PreToolUse hooks returning
  `permissionDecision: "deny"` to confine reads. Shows the hook API, no approval flow, no
  measurement.
- `managed_agents/CMA_agent_security_review.ipynb`: reviews finished sessions for followed
  injected instructions. After the fact, not prevention.
- Open PRs:
  - #790 `patterns/agents/deterministic_guardrails.ipynb`
    (https://github.com/anthropics/claude-cookbooks/pull/790): prompt-only rule against a
    deterministic pre-action check, measured on adversarial tasks including an injected
    policy update. Closest overlap. It gates write paths, not human approval, and does not
    count unnecessary prompts.
  - #729 `misc/human_in_the_loop_approval.ipynb`
    (https://github.com/anthropics/claude-cookbooks/pull/729): reversibility classifier plus
    approval request with timeout. Plain API, no measurement.
  - #633 `patterns/agents/human_in_the_loop_approvals.ipynb`
    (https://github.com/anthropics/claude-cookbooks/pull/633): tool-gated approval and
    approval records for regulated settings. No measurement.
  - #634 (prompt injection defenses), #783 (compliance agent with HITL), #828 and #711
    (guardrails). Related, none measure approval cost against injection on the Agent SDK.

What this project adds: approval enforced by a PreToolUse hook in the Agent SDK, tested against
injected instructions in files and tool results and against ambiguous requests, with three
counts: unapproved irreversible actions executed, unnecessary approval prompts, task success.
Keep, but the README must cite #790 and say what differs. If #790 merges first, narrow P5 to
the approval-cost measurement.

## P2. Structured output with validation

What exists:

- `tool_use/extracting_structured_json.ipynb` and `misc/how_to_enable_json_mode.ipynb`:
  getting JSON out (tool use, prompting, `output_config`).
- `tool_use/tool_use_with_pydantic.ipynb`: Pydantic validation of tool input.
- Open PRs #427, #431 fix schemas in the JSON notebook; #823 validates vulnerability reports
  against a JSON Schema. None measure semantic errors.

What this project adds: valid JSON that is semantically wrong (missing information,
contradictions, out-of-range values), compared across prompt-only, structured outputs, and
structured outputs plus a semantic validator with one repair; metrics are field accuracy and
invented values. Keep, scoped to the measurement.

## P4. Delegating to subagents

What exists:

- `patterns/agents/orchestrator_workers.ipynb`, `patterns/agents/async_multi_agent_orchestration.ipynb`,
  `patterns/agents/latency_multi_agent.ipynb` (latency budgets; says it does not measure
  answer quality), `multimodal/using_sub_agents.ipynb`,
  `managed_agents/CMA_coordinate_specialist_team.ipynb`, `CMA_watch_subagents_live.ipynb`.
- Open PRs #726 (pipeline vs barrier timing), #517, #553, #589 (multi-agent variants),
  #977 (subagent completion tracking).

What this project adds: single agent against lead plus scoped subagents on small and large
tasks, with total tokens from `model_usage` and a report of when subagents are worse. Overlap
is high on mechanics, low on measurement. Keep only if time remains (cut order: P3, then P4).

## P3. Prompt caching that stays warm

What exists:

- `misc/prompt_caching.ipynb`, `misc/speculative_prompt_caching.ipynb`,
  `cost_optimization/cost_optimization.ipynb`.
- Open PR #707 (https://github.com/anthropics/claude-cookbooks/pull/707): cache economics
  when a shared multi-agent prefix mutates, with a crossover analysis.
- The claude-api skill already audits code for silent cache invalidators.

What this project adds: at most a measured cache-read share for three specific mistakes
(timestamp in system prompt, reordered tools, edited history). Recommend dropping P3 unless
the other patterns finish early; it is first in the cut order.
