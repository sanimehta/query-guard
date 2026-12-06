DROP MATERIALIZED VIEW IF EXISTS mv_error_by_db, mv_error_by_qtype;
DROP VIEW IF EXISTS v_selfcons, v_baseline_flags, v_query_type, v_modeling CASCADE;

-- the modeling set: primary generations with SQL and a real label
CREATE VIEW v_modeling AS
SELECT g.generation_id, q.question_id, q.db_id, g.model, g.prompt_variant,
       g.sql_text, g.sql_norm, g.mean_logprob, g.min_logprob,
       NOT l.is_correct AS is_wrong
FROM generations g
JOIN questions q ON q.question_id = g.question_id
JOIN labels l ON l.generation_id = g.generation_id
WHERE g.sample_index = 0 AND g.sql_text IS NOT NULL AND l.match_type <> 'no_sql';

CREATE VIEW v_query_type AS
SELECT generation_id,
       CASE WHEN sql_norm ~* ' (union|intersect|except) ' THEN 'set_op'
            WHEN sql_norm ~* '[(] *select' THEN 'nested'
            WHEN sql_norm ~* ' join ' THEN 'join'
            WHEN sql_norm ~* 'group by' THEN 'group_by'
            WHEN sql_norm ~* '(count|sum|avg|min|max)[(]' THEN 'aggregate'
            ELSE 'simple' END AS qtype
FROM v_modeling;

-- baseline flags computed in SQL
CREATE VIEW v_baseline_flags AS
SELECT m.generation_id, m.db_id, m.is_wrong,
       (e.error IS NULL AND COALESCE(e.row_count, 0) = 0)::int AS b_empty,
       (e.error IS NOT NULL)::int AS b_error,
       (e.error IS NOT NULL OR COALESCE(e.row_count, 0) = 0)::int AS b_either
FROM v_modeling m JOIN executions e ON e.generation_id = m.generation_id;

-- self-consistency: fraction of sampled generations whose result differs from the primary
CREATE VIEW v_selfcons AS
WITH prim AS (
  SELECT g.generation_id, g.question_id, g.model, g.prompt_variant, e.result_hash AS h
  FROM generations g JOIN executions e ON e.generation_id = g.generation_id
  WHERE g.sample_index = 0),
samp AS (
  SELECT g.question_id, g.model, g.prompt_variant, e.result_hash AS h
  FROM generations g JOIN executions e ON e.generation_id = g.generation_id
  WHERE g.sample_index > 0)
SELECT p.generation_id, count(*) AS n_samples,
       1 - avg(COALESCE((s.h = p.h)::int, 0)) AS disagreement
FROM prim p JOIN samp s USING (question_id, model, prompt_variant)
GROUP BY p.generation_id;

CREATE MATERIALIZED VIEW mv_error_by_db AS
SELECT db_id, prompt_variant, count(*) AS n,
       round(avg(is_wrong::int)::numeric, 3)::float8 AS wrong_rate,
       RANK() OVER (PARTITION BY prompt_variant ORDER BY avg(is_wrong::int) DESC) AS wrong_rank
FROM v_modeling GROUP BY db_id, prompt_variant;

CREATE MATERIALIZED VIEW mv_error_by_qtype AS
SELECT t.qtype, m.prompt_variant, count(*) AS n,
       round(avg(m.is_wrong::int)::numeric, 3)::float8 AS wrong_rate
FROM v_modeling m JOIN v_query_type t ON t.generation_id = m.generation_id
GROUP BY t.qtype, m.prompt_variant;
