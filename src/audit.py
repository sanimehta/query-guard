import sys
import pandas as pd
from sqlalchemy import text
from src.db import engine

STRATA = ['mismatch', 'exact']
Q = '''
SELECT g.generation_id, q.db_id, q.question, q.gold_sql, g.sql_text AS gen_sql,
       l.match_type, l.is_correct,
       left(CAST(q.gold_rows AS TEXT), 300) AS gold_head,
       left(CAST(e.rows_json AS TEXT), 300) AS gen_head,
       NULL AS audit_is_correct, NULL AS audit_note
FROM labels l
JOIN generations g ON g.generation_id = l.generation_id
JOIN questions q ON q.question_id = g.question_id
LEFT JOIN executions e ON e.generation_id = g.generation_id
WHERE g.sample_index = 0 AND l.match_type = :mt
ORDER BY random() LIMIT :n'''


def export(n_each=20, path='reports/audit.csv'):
    frames = [pd.read_sql(text(Q), engine, params={'mt': mt, 'n': n_each}) for mt in STRATA]
    pd.concat(frames).to_csv(path, index=False, encoding='utf-8-sig')
    print('wrote', path)


def load(path='reports/audit.csv'):
    df = pd.read_csv(path, encoding='utf-8-sig').dropna(subset=['audit_is_correct'])
    upd = text('''UPDATE labels SET audited = true, audit_is_correct = :a, audit_note = :n
                  WHERE generation_id = :g''')
    with engine.begin() as c:
        for r in df.itertuples():
            note = None if pd.isna(r.audit_note) else str(r.audit_note)
            c.execute(upd, {'a': bool(r.audit_is_correct), 'n': note, 'g': int(r.generation_id)})
    df['agree'] = df.audit_is_correct.astype(bool) == df.is_correct.astype(bool)
    print(df.groupby('match_type').agree.agg(['mean', 'count']))
    print('overall agreement:', round(df.agree.mean(), 3))


if __name__ == '__main__':
    export() if sys.argv[1] == 'export' else load()
