# Database schema

PostgreSQL database `sqlguard`, created by `sql/schema.sql`. Generated queries are executed against the original Spider SQLite databases (opened read-only); PostgreSQL stores everything else. Python (SQLAlchemy, pandas) connects through `src/db.py`, and credentials come from the environment variables PGUSER, PGPASSWORD and PGHOST.

## Relationships

    questions 1 --- * generations 1 --- 0..1 executions
                                  1 --- 0..1 labels
                                  1 --- 0..1 features

## Tables

| Table | Primary key | Constraints | Holds |
| --- | --- | --- | --- |
| questions | question_id | unique (split, src_index) | split, db_id, question, gold_sql, gold_ordered, gold_error, gold_row_count, gold_rows (JSONB) |
| generations | generation_id | foreign key to questions; unique (question_id, model, prompt_variant, sample_index) | model, prompt_variant, sample_index, temperature, raw_output, sql_text, sql_norm, latency_ms, n_tokens, mean_logprob, min_logprob |
| executions | generation_id | foreign key to generations | error, timed_out, row_count, col_count, null_rate, result_hash, rows_json (JSONB), exec_ms |
| labels | generation_id | foreign key to generations | is_correct, match_type, audited, audit_is_correct, audit_note |
| features | generation_id | foreign key to generations | 35 columns: structure (19), schema usage (5), plan (5), result shape (6) |

## Views (sql/views.sql)

- `v_modeling`: primary generations (sample_index = 0) that have SQL and a label; the modeling set.
- `v_query_type`: query type (set_op, nested, join, group_by, aggregate, simple) per generation.
- `v_baseline_flags`: empty-result, execution-error and either flags per generation.
- `v_selfcons`: self-consistency disagreement, computed with a CTE over primary and sampled generations.
- `mv_error_by_db` and `mv_error_by_qtype` (materialized): wrong rate by database (ranked with a window function) and by query type.

## Python integration

- `src/db.py`: SQLAlchemy engine.
- Scripts write rows with parameterized INSERT/UPDATE statements (`src/generate.py`, `src/run_exec.py`, `src/label.py`, `src/features.py`).
- `src/baselines.py` reads the modeling set, features and baseline flags into a pandas DataFrame with one join query.

## Setup

See README.md. Create the database with `createdb sqlguard`, then `psql sqlguard -f sql/schema.sql`. To skip the hours of generation, restore the dump in `reports/sqlguard_dump.sql`.
