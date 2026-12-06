import sqlite3, time
from pathlib import Path
from src.config import SPIDER
from src.compare import canon_rows

MAX_ROWS = 20000


def db_path(db_id):
    return SPIDER / 'database' / db_id / (db_id + '.sqlite')


def connect(path, timeout_s=10):
    conn = sqlite3.connect(Path(path).resolve().as_uri() + '?mode=ro', uri=True)
    conn.text_factory = lambda b: b.decode('utf-8', errors='replace')
    deadline = time.time() + timeout_s
    conn.set_progress_handler(lambda: 1 if time.time() > deadline else 0, 10000)
    return conn


def run_sqlite(path, sql, timeout_s=10):
    t0 = time.time()
    conn = connect(path, timeout_s)
    out = {'rows': [], 'error': None, 'timed_out': False, 'col_count': 0}
    try:
        cur = conn.execute(sql)
        rows = cur.fetchmany(MAX_ROWS + 1)
        out['col_count'] = len(cur.description or [])
        if len(rows) > MAX_ROWS:
            out['error'] = 'TOO_MANY_ROWS'
            rows = []
        out['rows'] = canon_rows(rows)
    except sqlite3.Error as e:
        out['error'] = type(e).__name__ + ': ' + str(e)
        out['timed_out'] = 'interrupted' in str(e).lower()
    finally:
        conn.close()
    out['exec_ms'] = int((time.time() - t0) * 1000)
    return out
