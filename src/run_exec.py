import json, hashlib
from sqlalchemy import text
from tqdm import tqdm
from src.db import engine
from src.sqlexec import run_sqlite, db_path


def result_hash(rows):
    return hashlib.sha256(repr(sorted(rows)).encode()).hexdigest()[:16]


def null_rate(rows):
    cells = sum(len(r) for r in rows)
    if cells == 0:
        return None
    return sum(1 for r in rows for v in r if v == '<NULL>') / cells


def main():
    with engine.begin() as c:
        todo = c.execute(text('''SELECT g.generation_id, q.db_id, g.sql_text
                                 FROM generations g
                                 JOIN questions q ON q.question_id = g.question_id
                                 LEFT JOIN executions e ON e.generation_id = g.generation_id
                                 WHERE e.generation_id IS NULL AND g.sql_text IS NOT NULL''')).all()
    ins = text('''INSERT INTO executions (generation_id, error, timed_out, row_count,
                  col_count, null_rate, result_hash, rows_json, exec_ms)
                  VALUES (:g, :e, :t, :n, :cc, :nr, :h, CAST(:rows AS JSONB), :ms)
                  ON CONFLICT DO NOTHING''')
    for gid, db_id, sql in tqdm(todo):
        r = run_sqlite(db_path(db_id), sql, timeout_s=10)
        failed = r['error'] is not None
        rows = r['rows']
        with engine.begin() as c:
            c.execute(ins, {'g': gid, 'e': r['error'], 't': r['timed_out'],
                            'n': None if failed else len(rows), 'cc': r['col_count'],
                            'nr': None if failed else null_rate(rows),
                            'h': None if failed else result_hash(rows),
                            'rows': json.dumps(rows), 'ms': r['exec_ms']})


if __name__ == '__main__':
    main()
