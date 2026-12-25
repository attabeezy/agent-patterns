# Ledger format

Each project appends to `<project>/ledger.csv` (committed; contains no secrets). Header:

    timestamp,project,script,provider,model,calls,input_tokens,output_tokens,cache_read_tokens,cache_write_tokens,cost_usd,cost_source,note

- timestamp: ISO-8601 UTC at the end of the batch.
- provider: `anthropic` or `openrouter`.
- calls: API calls or agent runs in this row (one row per batch is fine).
- cost_usd: dollars, 6 decimals.
- cost_source: `result_message` (Agent SDK total_cost_usd), `api_usage_x_price` (computed from usage and the price table in code), or `openrouter_usage` (from OpenRouter's returned cost field).
- note: sweep id or short reason, no commas.

Every live code path writes its row even when the batch fails part way. Offline and recorded runs write nothing. The lead totals all three ledgers at each checkpoint into COORDINATION.md.

Spending cap for this project: $4 Anthropic.
