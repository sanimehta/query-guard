from sqlalchemy import text
from src.db import engine
from src.compare import compare, CORRECT_TYPES


def main():
    with engine.begin() as c:
        todo = c.execute(text('''SELECT g.generation_id, g.sql_text, e.error, e.rows_json,
                                        q.gold_rows, q.gold_ordered
                                 FROM generations g
                                 JOIN questions q ON q.question_id = g.question_id
                                 LEFT JOIN executions e ON e.generation_id = g.generation_id
                                 LEFT JOIN labels l ON l.generation_id = g.generation_id
                                 WHERE l.generation_id IS NULL AND q.gold_error IS NULL''')).all()
    ins = text('''INSERT INTO labels (generation_id, is_correct, match_type)
                  VALUES (:g, :c, :m) ON CONFLICT DO NOTHING''')
    with engine.begin() as c:
        for gid, sql, err, rows_json, gold_rows, ordered in todo:
            if sql is None:
                mt = 'no_sql'
            elif err:
                mt = 'error'
            else:
                mt = compare(rows_json or [], gold_rows or [], bool(ordered))
            c.execute(ins, {'g': gid, 'c': mt in CORRECT_TYPES, 'm': mt})
    print('labeled', len(todo))


if __name__ == '__main__':
    main()
