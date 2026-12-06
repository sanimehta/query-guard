import sqlite3
from src.sqlexec import db_path

NL = chr(10)
SYSTEM = ('You are an expert SQLite programmer. Given a database schema and a question, '
          'reply with exactly one SQLite query inside a sql code block and nothing else.')
FEWSHOT = (
    'Example schema: CREATE TABLE pet (id INT, name TEXT, age INT);' + NL +
    'Example question: How many pets are older than 3?' + NL +
    'Example answer:' + NL + '```sql' + NL +
    'SELECT count(*) FROM pet WHERE age > 3;' + NL + '```'
)


def schema_ddl(db_id):
    conn = sqlite3.connect(db_path(db_id))
    rows = conn.execute('''SELECT sql FROM sqlite_master
                           WHERE type = 'table' AND sql IS NOT NULL''').fetchall()
    conn.close()
    return (NL * 2).join(r[0] for r in rows)


def sample_rows(db_id, n=3):
    conn = sqlite3.connect(db_path(db_id))
    conn.text_factory = lambda b: b.decode('utf-8', errors='replace')
    tables = [r[0] for r in conn.execute('''SELECT name FROM sqlite_master WHERE type = 'table' ''')]
    out = []
    for t in tables:
        rows = conn.execute('SELECT * FROM [' + t + '] LIMIT ' + str(n)).fetchall()
        out.append('-- ' + t + ' sample rows: ' + repr(rows))
    conn.close()
    return NL.join(out)


def build_messages(variant, db_id, question):
    ddl = schema_ddl(db_id)
    q = 'Question: ' + question
    if variant == 'v1_schema':
        user = ddl + NL * 2 + q
    elif variant == 'v2_rows':
        user = ddl + NL * 2 + sample_rows(db_id) + NL * 2 + q
    elif variant == 'v3_fewshot':
        user = FEWSHOT + NL * 2 + ddl + NL * 2 + q
    else:
        raise ValueError(variant)
    return [{'role': 'system', 'content': SYSTEM}, {'role': 'user', 'content': user}]
