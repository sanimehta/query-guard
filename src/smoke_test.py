import json, sqlite3
import ollama
from sqlalchemy import text
from src.config import SPIDER, MODEL
from src.db import engine


def main():
    dev = json.load(open(SPIDER / 'dev.json', encoding='utf-8'))
    ex = dev[0]
    print('dev questions:', len(dev))
    path = SPIDER / 'database' / ex['db_id'] / (ex['db_id'] + '.sqlite')
    rows = sqlite3.connect(path).execute(ex['query']).fetchall()
    print('gold query rows:', len(rows))
    with engine.begin() as c:
        print('postgres ok:', c.execute(text('select 1')).scalar())
    r = ollama.chat(model=MODEL, logprobs=True,
                    messages=[{'role': 'user', 'content': 'Say OK'}])
    print('model says:', r['message']['content'])
    lp = r.get('logprobs') or []
    print('logprob entries:', len(lp))
    if lp:
        print('first entry:', lp[0])


if __name__ == '__main__':
    main()
