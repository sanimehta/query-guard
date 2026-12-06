import numpy as np
import pandas as pd
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from sklearn.metrics import roc_auc_score, roc_curve
from sklearn.model_selection import GroupKFold, LeaveOneGroupOut
from lightgbm import LGBMClassifier
from query_guard.featurize import GROUPS, TIER_A, TIER_B
from src.baselines import load_dataset, baseline_scores


def splitter(groups):
    return LeaveOneGroupOut() if groups.nunique() <= 25 else GroupKFold(n_splits=10)


def make_model():
    return LGBMClassifier(n_estimators=300, learning_rate=0.05, num_leaves=15,
                          min_child_samples=20, subsample=0.8, subsample_freq=1,
                          colsample_bytree=0.8, class_weight='balanced',
                          random_state=42, verbose=-1)


def oof_scores(df, cols):
    X, y, g = df[cols].values.astype(float), df['y'].values, df['db_id']
    out = np.zeros(len(df))
    for tr, te in splitter(g).split(X, y, g):
        assert set(g.iloc[tr]).isdisjoint(set(g.iloc[te])), 'database leaked across folds'
        model = make_model().fit(X[tr], y[tr])
        out[te] = model.predict_proba(X[te])[:, 1]
    return out


def tpr_precision_at_fpr(y, s, target=0.10):
    fpr, tpr, thr = roc_curve(y, s)
    i = max(np.searchsorted(fpr, target, side='right') - 1, 0)
    pred = s >= thr[i]
    prec = (pred & (y == 1)).sum() / max(pred.sum(), 1)
    return tpr[i], prec


def bootstrap(df, scores, n_boot=1000, seed=0):
    # resample whole databases with replacement
    rng = np.random.default_rng(seed)
    dbs = df['db_id'].unique()
    by_db = {d: np.where(df['db_id'].values == d)[0] for d in dbs}
    res = {k: [] for k in scores}
    for _ in range(n_boot):
        idx = np.concatenate([by_db[d] for d in rng.choice(dbs, size=len(dbs), replace=True)])
        y = df['y'].values[idx]
        if y.min() == y.max():
            continue
        for k, s in scores.items():
            res[k].append(roc_auc_score(y, s[idx]))
    return {k: np.array(v) for k, v in res.items()}


def main():
    df = load_dataset()
    df = df[df['prompt_variant'] == 'v1_schema']
    if df['disagreement'].notna().any():   # self-consistency samples exist: compare on the same rows
        df = df.dropna(subset=['disagreement'])
    df = df.reset_index(drop=True)
    print('rows:', len(df), 'databases:', df['db_id'].nunique(), 'wrong rate:', round(df['y'].mean(), 3))

    scores = baseline_scores(df)
    scores['lgbm_A'] = oof_scores(df, TIER_A)
    scores['lgbm_B'] = oof_scores(df, TIER_B)
    for g in GROUPS:   # ablation: drop one feature group from Tier B
        cols = [c for name, cs in GROUPS.items() if name != g for c in cs]
        scores['lgbm_B_minus_' + g] = oof_scores(df, cols)

    pd.DataFrame({'generation_id': df['generation_id'], 'y': df['y'],
                  'lgbm_A': scores['lgbm_A'], 'lgbm_B': scores['lgbm_B']}).to_csv('reports/oof.csv', index=False)

    boots = bootstrap(df, scores)
    y = df['y'].values
    rows = []
    for k, s in scores.items():
        a = boots[k]
        if len(np.unique(s)) <= 2:   # binary flag: report its own operating point
            pred = s > 0
            tpr = (pred & (y == 1)).sum() / (y == 1).sum()
            fpr = (pred & (y == 0)).sum() / (y == 0).sum()
            prec = (pred & (y == 1)).sum() / max(pred.sum(), 1)
        else:
            tpr, prec = tpr_precision_at_fpr(y, s)
            fpr = 0.10
        rows.append({'name': k, 'auroc': roc_auc_score(y, s), 'lo': np.percentile(a, 2.5),
                     'hi': np.percentile(a, 97.5), 'tpr': tpr, 'precision': prec, 'fpr': fpr})
    table = pd.DataFrame(rows)
    table.to_csv('reports/results.csv', index=False)
    print(table.round(3).to_string(index=False))

    # success criterion: paired bootstrap difference against the best baseline
    base_names = [k for k in scores if k.startswith('base_')]
    best = max(base_names, key=lambda k: roc_auc_score(y, scores[k]))
    for m in ['lgbm_A', 'lgbm_B']:
        d = boots[m] - boots[best]
        print(m, 'minus', best, 'AUROC diff 95% CI:', np.percentile(d, [2.5, 97.5]).round(3))
    make_figures(df, scores, best)


def make_figures(df, scores, best):
    y = df['y'].values
    plt.figure(figsize=(5, 5))
    for k in [best, 'lgbm_A', 'lgbm_B']:
        fpr, tpr, _ = roc_curve(y, scores[k])
        plt.plot(fpr, tpr, label=k + ' (AUROC %.3f)' % roc_auc_score(y, scores[k]))
    plt.plot([0, 1], [0, 1], 'k:')
    plt.xlabel('false positive rate'); plt.ylabel('true positive rate')
    plt.legend(fontsize=7); plt.savefig('figures/roc.png', dpi=200, bbox_inches='tight'); plt.close()

    full = roc_auc_score(y, scores['lgbm_B'])
    names = ['lgbm_B_minus_' + g for g in GROUPS]
    drops = [full - roc_auc_score(y, scores[n]) for n in names]
    plt.figure(figsize=(5, 3.5))
    plt.barh([n.replace('lgbm_B_minus_', '') for n in names], drops, color='steelblue')
    plt.xlabel('AUROC lost when this group is removed')
    plt.savefig('figures/ablation.png', dpi=200, bbox_inches='tight'); plt.close()

    model = make_model().fit(df[TIER_B].values.astype(float), y)   # explanation only, not evaluation
    imp = pd.Series(model.booster_.feature_importance('gain'), index=TIER_B).sort_values().tail(15)
    plt.figure(figsize=(5, 4)); imp.plot.barh(color='steelblue')
    plt.xlabel('gain'); plt.savefig('figures/importance.png', dpi=200, bbox_inches='tight'); plt.close()


if __name__ == '__main__':
    main()
