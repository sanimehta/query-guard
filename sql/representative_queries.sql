-- Representative queries for the sqlguard database. Run with: psql sqlguard -f sql/representative_queries.sql

-- 1. Label distribution with a window function (share of all primary generations)
SELECT l.match_type, count(*) AS n,
       round(100.0 * count(*) / sum(count(*)) OVER (), 1) AS pct
FROM labels l JOIN generations g USING (generation_id)
WHERE g.sample_index = 0
GROUP BY l.match_type
ORDER BY n DESC;

-- 2. Wrong rate per database, ranked (window function)
SELECT q.db_id, count(*) AS n,
       round(avg((NOT l.is_correct)::int), 3) AS wrong_rate,
       RANK() OVER (ORDER BY avg((NOT l.is_correct)::int) DESC) AS wrong_rank
FROM labels l
JOIN generations g USING (generation_id)
JOIN questions q USING (question_id)
WHERE g.sample_index = 0
GROUP BY q.db_id
ORDER BY wrong_rank;

-- 3. Self-consistency: share of sampled answers whose result differs from the primary answer (CTEs)
WITH prim AS (
  SELECT g.generation_id, g.question_id, g.model, g.prompt_variant, e.result_hash AS h
  FROM generations g JOIN executions e USING (generation_id)
  WHERE g.sample_index = 0),
samp AS (
  SELECT g.question_id, g.model, g.prompt_variant, e.result_hash AS h
  FROM generations g JOIN executions e USING (generation_id)
  WHERE g.sample_index > 0)
SELECT p.generation_id, count(*) AS n_samples,
       1 - avg(COALESCE((s.h = p.h)::int, 0)) AS disagreement
FROM prim p JOIN samp s USING (question_id, model, prompt_variant)
GROUP BY p.generation_id
ORDER BY disagreement DESC
LIMIT 20;

-- 4. Wrong rate by query type (view join)
SELECT t.qtype, count(*) AS n, round(avg(m.is_wrong::int), 3) AS wrong_rate
FROM v_modeling m JOIN v_query_type t USING (generation_id)
GROUP BY t.qtype
ORDER BY wrong_rate DESC;

-- 5. Do features separate wrong from correct queries? (join with the features table)
SELECT m.is_wrong, count(*) AS n,
       round(avg(f.n_joins), 2) AS avg_joins,
       round(avg(f.sql_len), 1) AS avg_sql_len,
       round(avg(f.explain_failed), 3) AS plan_failure_rate
FROM v_modeling m JOIN features f USING (generation_id)
GROUP BY m.is_wrong;

-- 6. Label audit agreement per match type
SELECT l.match_type, count(*) AS audited,
       round(avg((l.is_correct = l.audit_is_correct)::int), 2) AS agreement
FROM labels l
WHERE l.audited
GROUP BY l.match_type;

-- 7. Empty generated results per database (conditional aggregation)
SELECT q.db_id, count(*) AS n,
       count(*) FILTER (WHERE e.row_count = 0) AS empty_results
FROM generations g
JOIN executions e USING (generation_id)
JOIN questions q USING (question_id)
WHERE g.sample_index = 0
GROUP BY q.db_id
ORDER BY empty_results DESC;
