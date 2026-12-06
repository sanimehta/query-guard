import sqlite3
import pandas as pd
from sqlalchemy import text
from tqdm import tqdm
from src.db import engine
from src.sqlexec import db_path
from query_guard.featurize import featurize_pre, load_schema, result_feats, ALL_COLS


def nz(x, default=0):
    return default if pd.isna(x) else x


def main():
    todo = pd.read_sql(text('''SELECT m.generation_id, m.db_id, m.sql_text,
                                      e.error, e.timed_out, e.row_count, e.col_count, e.null_rate
                               FROM v_modeling m
                               JOIN executions e ON e.generation_id = m.generation_id
                               LEFT JOIN features f ON f.generation_id = m.generation_id
                               WHERE f.generation_id IS NULL'''), engine)
    cache, rows = {}, []
    for r in tqdm(todo.itertuples(), total=len(todo)):
        if r.db_id not in cache:
            # plain read-only connection: no timeout handler, it would fire later on a cached connection
            conn = sqlite3.connect(db_path(r.db_id).resolve().as_uri() + '?mode=ro', uri=True)
            cache[r.db_id] = (conn, load_schema(conn))
        conn, schema = cache[r.db_id]
        f = featurize_pre(conn, r.sql_text, schema)
        err = r.error if isinstance(r.error, str) else None
        f.update(result_feats(err, bool(nz(r.timed_out, False)), int(nz(r.row_count)),
                              int(nz(r.col_count)), float(nz(r.null_rate, 0.0))))
        f['generation_id'] = int(r.generation_id)
        rows.append(f)
    df = pd.DataFrame(rows)[['generation_id'] + ALL_COLS]
    df.to_sql('features', engine, if_exists='append', index=False)
    print('features written:', len(df))


if __name__ == '__main__':
    main()
