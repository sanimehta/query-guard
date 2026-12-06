from sqlalchemy import text
from src.db import engine
from src.sqlexec import run_sqlite, db_path
from src.compare import compare

with engine.begin() as c:
    rows = c.execute(text('SELECT question_id, db_id, gold_sql, gold_rows, gold_ordered FROM questions WHERE gold_error IS NULL')).all()
bad = 0
for qid, db, sql, gold, ordered in rows:
    r = run_sqlite(db_path(db), sql, timeout_s=30)
    if compare(r['rows'], gold or [], bool(ordered)) not in ('exact', 'exact_empty'):
        bad += 1
print('checked', len(rows), 'mismatches', bad)
