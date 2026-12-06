-- sql/schema.sql
DROP TABLE IF EXISTS features, labels, executions, generations, questions CASCADE;

CREATE TABLE questions (
    question_id SERIAL PRIMARY KEY,
    split TEXT NOT NULL CHECK (split IN ('dev', 'train')),
    src_index INT NOT NULL,
    db_id TEXT NOT NULL,
    question TEXT NOT NULL,
    gold_sql TEXT NOT NULL,
    gold_ordered BOOLEAN,
    gold_error TEXT,
    gold_row_count INT,
    gold_rows JSONB,
    UNIQUE (split, src_index)
);
CREATE INDEX idx_questions_db ON questions (db_id);

CREATE TABLE generations (
    generation_id SERIAL PRIMARY KEY,
    question_id INT NOT NULL REFERENCES questions (question_id),
    model TEXT NOT NULL,
    prompt_variant TEXT NOT NULL,
    sample_index INT NOT NULL DEFAULT 0,   -- 0 = primary greedy, 1..k = sampled
    temperature REAL NOT NULL,
    raw_output TEXT,
    sql_text TEXT,
    sql_norm TEXT,
    latency_ms INT,
    n_tokens INT,
    mean_logprob DOUBLE PRECISION,
    min_logprob DOUBLE PRECISION,
    created_at TIMESTAMPTZ DEFAULT now(),
    UNIQUE (question_id, model, prompt_variant, sample_index)
);
CREATE INDEX idx_gen_model ON generations (model, prompt_variant);
CREATE INDEX idx_gen_question ON generations (question_id);

CREATE TABLE executions (
    generation_id INT PRIMARY KEY REFERENCES generations (generation_id),
    error TEXT,
    timed_out BOOLEAN NOT NULL DEFAULT false,
    row_count INT,
    col_count INT,
    null_rate DOUBLE PRECISION,
    result_hash TEXT,   -- order-insensitive hash of canonical rows
    rows_json JSONB,    -- canonical rows (capped), used for labeling
    exec_ms INT
);

CREATE TABLE labels (
    generation_id INT PRIMARY KEY REFERENCES generations (generation_id),
    is_correct BOOLEAN NOT NULL,
    match_type TEXT NOT NULL,   -- exact, exact_empty, col_perm, mismatch, error, no_sql
    audited BOOLEAN NOT NULL DEFAULT false,
    audit_is_correct BOOLEAN,
    audit_note TEXT
);

CREATE TABLE features (
    generation_id INT PRIMARY KEY REFERENCES generations (generation_id),
    -- structure
    parse_ok INT, n_joins INT, n_tables INT, n_selects INT, n_subqueries INT,
    max_depth INT, n_aggs INT, n_setops INT, has_groupby INT, has_having INT,
    has_orderby INT, has_limit INT, has_distinct INT, n_and INT, n_or INT,
    n_like INT, n_cmp INT, n_select_cols INT, sql_len INT,
    -- schema usage
    n_bad_tables INT, n_bad_cols INT, n_ambiguous_cols INT,
    n_joins_off_fk INT, n_cross_joins INT,
    -- plan
    explain_failed INT, plan_steps INT, plan_scans INT, plan_searches INT,
    plan_temp_btree INT,
    -- result shape (post-execution)
    has_error INT, timed_out INT, is_empty INT, row_count INT, col_count INT,
    null_rate DOUBLE PRECISION
);
