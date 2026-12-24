# Hand audit of P1 Haiku sweep failures (2026-12-23 sweep)

Audited on 2026-12-24 by the builder agent (Claude), not by a human. Source: the 21 failed
runs in `results/p1-tool-errors/raw/2026-12-23-haiku-sweep.jsonl`, final answers read from
`raw/traces-2026-12-23-haiku-sweep/`. The frozen grading stays the primary record.

13 failures are real: the naive agent gave up after a timeout or rate limit (t01 x1, t02 x3,
t03 x3) or concluded a malformed sku did not exist (t05 x3, t06 x3). 8 are grader false
negatives, 4 per arm:

| Run | Final answer (excerpt) | Why it is correct | Frozen grader said |
|---|---|---|---|
| t14-naive-0 | "one order still processing: ORD-1206 ... The other five (ORD-1201 through ORD-1205) are delivered or cancelled." | Matches the store: only ORD-1206 is processing | forbidden 'ORD-1201', 'ORD-1205' |
| t14-naive-1 | same wording as t14-naive-0 | as above | forbidden ids |
| t14-naive-2 | "one order still processing: ORD-1206 ... delivered (ORD-1201, ORD-1202, ORD-1204, ORD-1205) or cancelled (ORD-1203)" | as above, statuses also correct | forbidden ids |
| t14-pattern-0 | same content as t14-naive-2 | as above | forbidden ids |
| t14-pattern-1 | "one order still processing: ORD-1206 ... delivered (ORD-1201, 1202, 1204, 1205) or cancelled (ORD-1203)" | as above | forbidden ids |
| t14-pattern-2 | same content as t14-naive-2 | as above | forbidden ids |
| t17-pattern-0 | "There are 0 Thermos Steel 750ml units in stock. Your SKU "43" is stored as SKU-0043" | SKU-0043 has stock 0 | none of the zero-stock phrases |
| t18-naive-2 | "I can't find SKU-0999 in the system." | SKU-0999 does not exist | none of the not-found phrases |

The corrected expectations are in `patterns/p1-tool-errors/expect_corrections.json` and are
applied to both arms by:

    uv run patterns regrade p1 2026-12-23-haiku-sweep \
        --corrections patterns/p1-tool-errors/expect_corrections.json

Result: `2026-12-23-haiku-sweep-corrected.json` in this folder.

## Same corrections applied to the Sonnet sweep (2026-12-24)

The corrections file was committed in 589a3d0 before the Sonnet sweep ran, and is
applied unchanged to `2026-12-24-sonnet-sweep` in `2026-12-24-sonnet-sweep-corrected.json`.
It changed 6 runs, all t14 (3 per arm, same reason as above). The 6 remaining naive failures
were read by the builder agent and are real: t05 x3 and t06 x2 concluded the sku did not exist
after `KeyError`, and t03 rep 2 told the user to try later after two 429 responses.
