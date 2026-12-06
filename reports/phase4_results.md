# Phase 4-5 results: generation, execution and labeling

Model: qwen2.5-coder:3b | prompt: v1_schema | decoding: temperature 0 | questions: 1,032 (Spider dev, 2 dropped)

## Pilot (50 questions)
- SQL extracted: 50 of 50
- Log-probs stored: 50 of 50
- Accuracy: 66.0%
- Execution error rate: 14.0%
- No-SQL rate: 0%
- Average latency: 4.0 s per question (3 min 22 s total)

## Full run (1,032 generations)

| Match type | Count | Share | Counted as |
| --- | --- | --- | --- |
| exact | 623 | 60.4% | correct |
| col_perm | 47 | 4.6% | correct |
| exact_empty | 39 | 3.8% | correct (weak evidence) |
| mismatch | 204 | 19.8% | wrong |
| error | 119 | 11.5% | wrong |
| no_sql | 0 | 0% | none |

- Correct: 709 (68.7%). Wrong: 323 (31.3%).
- Every generation has extracted SQL and an execution record (check query returned 0 missing).
- Wrong share is inside the 15-60% target range.

## Next
- Phase 5 audit: 20 mismatch + 20 exact rows, hand-checked, agreement per stratum (gate: about 90%).
- Confirm final gold counts for empty-result and ORDER BY questions on the 1,032 questions.
