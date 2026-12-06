import pandas as pd
from src.db import engine

Q = '''SELECT m.generation_id, m.db_id, m.prompt_variant, CAST(m.is_wrong AS INT) AS y,
       b.b_empty, b.b_error, b.b_either,
       m.mean_logprob, s.disagreement, f.*
FROM v_modeling m
JOIN features f ON f.generation_id = m.generation_id
JOIN v_baseline_flags b ON b.generation_id = m.generation_id
LEFT JOIN v_selfcons s ON s.generation_id = m.generation_id'''


def load_dataset():
    df = pd.read_sql(Q, engine)
    return df.loc[:, ~df.columns.duplicated()]


def baseline_scores(df):
    # every score: higher = more likely wrong
    s = {
        'base_empty': df['b_empty'].values.astype(float),
        'base_error': df['b_error'].values.astype(float),
        'base_either': df['b_either'].values.astype(float),
        'base_logprob': -df['mean_logprob'].fillna(df['mean_logprob'].min()).values.astype(float),
    }
    if df['disagreement'].notna().any():
        s['base_selfcons'] = df['disagreement'].fillna(0).values.astype(float)
    return s
