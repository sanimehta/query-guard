import json
import sqlglot
from sqlalchemy import text
from tqdm import tqdm
from src.db import engine
from src.sqlexec import run_sqlite, db_path


def is_ordered(sql):
    try:
        t = sqlglot.parse_one(sql, read='sqlite')
        return t.args.get('order') is not None
    except Exception:
        return 'order by' in sql.lower()


def main():
    with engine.begin() as c:
        qs = c.execute(text('''SELECT question_id, db_id, gold_sql FROM questions
                               WHERE gold_row_count IS NULL AND gold_error IS NULL''')).all()
    upd = text('''UPDATE questions SET gold_ordered = :o, gold_error = :e,
                  gold_row_count = :n, gold_rows = CAST(:rows AS JSONB)
                  WHERE question_id = :q''')
    for qid, db_id, sql in tqdm(qs):
        r = run_sqlite(db_path(db_id), sql, timeout_s=30)
        with engine.begin() as c:
            c.execute(upd, {'o': is_ordered(sql), 'e': r['error'], 'n': len(r['rows']),
                            'rows': json.dumps(r['rows']), 'q': qid})


if __name__ == '__main__':
    main()
