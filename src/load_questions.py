import argparse, json, random
from collections import defaultdict
from sqlalchemy import text
from src.config import SPIDER, SEED
from src.db import engine


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--split', choices=['dev', 'train'], default='dev')
    ap.add_argument('--max_per_db', type=int, default=0)   # 0 = keep all
    a = ap.parse_args()
    fname = 'dev.json' if a.split == 'dev' else 'train_spider.json'
    data = json.load(open(SPIDER / fname, encoding='utf-8'))
    items = list(enumerate(data))
    if a.max_per_db:
        by_db = defaultdict(list)
        for i, ex in items:
            by_db[ex['db_id']].append((i, ex))
        rng = random.Random(SEED)
        items = []
        for db, lst in by_db.items():
            items += rng.sample(lst, min(a.max_per_db, len(lst)))
    sql = text('''INSERT INTO questions (split, src_index, db_id, question, gold_sql)
                  VALUES (:s, :i, :d, :q, :g) ON CONFLICT DO NOTHING''')
    with engine.begin() as c:
        for i, ex in items:
            c.execute(sql, {'s': a.split, 'i': i, 'd': ex['db_id'],
                            'q': ex['question'], 'g': ex['query']})
    print('loaded', len(items), 'questions from', a.split)


if __name__ == '__main__':
    main()
