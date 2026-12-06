import argparse, re, time
import ollama
import sqlglot
from sqlalchemy import text
from tqdm import tqdm
from src.config import MODEL
from src.db import engine
from src.prompts import build_messages

FENCE = re.compile('```(?:sql)?(.*?)```', re.S | re.I)


def extract_sql(raw):
    m = FENCE.search(raw)
    s = (m.group(1) if m else raw).strip()
    s = s.split(';')[0].strip()   # keep the first statement only
    return s or None


def normalize(sql):
    try:
        return sqlglot.parse_one(sql, read='sqlite').sql(dialect='sqlite', normalize=True)
    except Exception:
        return ' '.join(sql.lower().split())


def call_model(messages, temperature, seed):
    t0 = time.time()
    r = ollama.chat(model=MODEL, messages=messages, logprobs=True,
                    options={'temperature': temperature, 'seed': seed, 'num_predict': 400})
    ms = int((time.time() - t0) * 1000)
    raw = r['message']['content']
    # entry fields were printed by the smoke test; adjust if yours differ
    lps = [e['logprob'] for e in (r.get('logprobs') or [])]
    return raw, ms, lps


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--variant', default='v1_schema')
    ap.add_argument('--sample_index', type=int, default=0)
    ap.add_argument('--temperature', type=float, default=0.0)
    ap.add_argument('--split', default='dev')
    ap.add_argument('--limit', type=int, default=0)
    a = ap.parse_args()
    with engine.begin() as c:
        todo = c.execute(text('''
            SELECT q.question_id, q.db_id, q.question FROM questions q
            WHERE q.split = :s AND NOT EXISTS (
                SELECT 1 FROM generations g WHERE g.question_id = q.question_id
                AND g.model = :m AND g.prompt_variant = :v AND g.sample_index = :i)
            ORDER BY md5(CAST(q.question_id AS TEXT))'''),
            {'s': a.split, 'm': MODEL, 'v': a.variant, 'i': a.sample_index}).all()
    if a.limit:
        todo = todo[:a.limit]
    ins = text('''INSERT INTO generations (question_id, model, prompt_variant, sample_index,
                  temperature, raw_output, sql_text, sql_norm, latency_ms, n_tokens,
                  mean_logprob, min_logprob)
                  VALUES (:q, :m, :v, :i, :t, :raw, :sql, :norm, :ms, :n, :mean, :min)
                  ON CONFLICT DO NOTHING''')
    for qid, db_id, question in tqdm(todo):
        msgs = build_messages(a.variant, db_id, question)
        raw, ms, lps = call_model(msgs, a.temperature, seed=a.sample_index)
        sql = extract_sql(raw)
        with engine.begin() as c:
            c.execute(ins, {'q': qid, 'm': MODEL, 'v': a.variant, 'i': a.sample_index,
                            't': a.temperature, 'raw': raw, 'sql': sql,
                            'norm': normalize(sql) if sql else None, 'ms': ms,
                            'n': len(lps),
                            'mean': sum(lps) / len(lps) if lps else None,
                            'min': min(lps) if lps else None})


if __name__ == '__main__':
    main()
