Leakage review

- No feature reads gold_sql, gold_rows or the label.
- Tier A features read only the SQL text and the schema (the plan step prepares the query but returns no rows).
- Result features describe the generated query's own output, never a comparison with the gold output.
- Evaluation splits by database, so no schema information leaks across folds.
