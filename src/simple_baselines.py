"""Post-hoc baselines and operating points from the archived PostgreSQL dump.
Run from repository root: python -m src.simple_baselines
No database server or LLM calls required; uses archived out-of-fold predictions.
"""
import re
from pathlib import Path
import numpy as np
import pandas as pd
from sklearn.metrics import roc_auc_score, roc_curve


def read_copy(table):
    path = Path('reports/sqlguard_dump.sql')
    with path.open(encoding='utf-8') as stream:
        for line in stream:
            match = re.match(rf'COPY public\.{table} \((.*?)\) FROM stdin;', line)
            if match:
                cols = match[1].split(', ')
                rows = []
                for row in stream:
                    if row.rstrip('\n') == r'\.' :
                        break
                    rows.append(row.rstrip('\n').split('\t'))
                return pd.DataFrame(rows, columns=cols).replace(r'\N', None)
    raise ValueError(f'Missing COPY table {table}')


def main():
    f = read_copy('features')
    g = read_copy('generations')
    q = read_copy('questions')
    e = read_copy('executions')
    for frame in (f,g,e):
        frame['generation_id'] = frame.generation_id.astype(int)
    df = pd.read_csv('reports/oof.csv').merge(f, on='generation_id', validate='one_to_one').merge(g[['generation_id','question_id','mean_logprob']],on='generation_id',validate='one_to_one').merge(q[['question_id','db_id']],on='question_id',validate='many_to_one')
    assert len(df)==1032 and df.y.sum()==323
    hashes=g.merge(e[['generation_id','result_hash']],on='generation_id')
    keys=['question_id','model','prompt_variant']
    prim=hashes[hashes.sample_index=='0'][keys+['generation_id','result_hash']]
    samp=hashes[hashes.sample_index!='0'].merge(prim,on=keys,suffixes=('_sample','_primary'))
    samp['different']=~(samp.result_hash_sample.notna() & samp.result_hash_primary.notna() & (samp.result_hash_sample==samp.result_hash_primary))
    disagreement=samp.groupby('generation_id_primary').different.mean()
    df['selfcons']=df.generation_id.map(disagreement)
    scores={'join_count':df.n_joins.astype(float).values,'sql_length':df.sql_len.astype(float).values,'lgbm_A':df.lgbm_A.values,'lgbm_B':df.lgbm_B.values,'selfcons':df.selfcons.values,'logprob':-df.mean_logprob.astype(float).values}
    y=df.y.values; rng=np.random.default_rng(0); groups=df.db_id.unique(); indices={d:np.flatnonzero(df.db_id.values==d) for d in groups}; boots={k:[] for k in scores}
    for _ in range(1000):
        ix=np.concatenate([indices[d] for d in rng.choice(groups,len(groups),replace=True)])
        if len(np.unique(y[ix]))<2: continue
        for k,s in scores.items(): boots[k].append(roc_auc_score(y[ix],s[ix]))
    rows=[]
    for k,s in scores.items():
        fpr,tpr,threshold=roc_curve(y,s); i=np.flatnonzero(fpr<=.10)[-1]; pred=s>=threshold[i]; lo,hi=np.percentile(boots[k],[2.5,97.5]); silent=df.has_error.astype(int).values==0
        rows.append(dict(name=k,auroc=roc_auc_score(y,s),lo=lo,hi=hi,silent_auroc=roc_auc_score(y[silent],s[silent]),fpr=fpr[i],tpr=tpr[i],precision=(pred & (y==1)).sum()/max(pred.sum(),1)))
    out=pd.DataFrame(rows); out.to_csv('reports/simple_baselines.csv',index=False); print(out.to_string(index=False))
    bad=(df.n_bad_tables.astype(int)+df.n_bad_cols.astype(int))>0; fail=df.explain_failed.astype(int)>0
    print(pd.crosstab(bad,fail)); print('B-A paired CI',np.percentile(np.array(boots['lgbm_B'])-boots['lgbm_A'],[2.5,97.5]))

if __name__=='__main__': main()
