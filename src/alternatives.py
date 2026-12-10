import numpy as np
import pandas as pd
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import roc_auc_score
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler
from sklearn.tree import DecisionTreeClassifier, plot_tree, export_text
from query_guard.featurize import TIER_A, TIER_B
from src.baselines import load_dataset
from src.evaluate import splitter, oof_scores, bootstrap


def make_logreg():
    return make_pipeline(StandardScaler(), LogisticRegression(max_iter=2000, class_weight='balanced'))


def make_tree():
    return DecisionTreeClassifier(max_depth=3, min_samples_leaf=30, class_weight='balanced', random_state=42)


def oof_generic(df, cols, factory):
    X, y, g = df[cols].values.astype(float), df['y'].values, df['db_id']
    out = np.zeros(len(df))
    for tr, te in splitter(g).split(X, y, g):
        assert set(g.iloc[tr]).isdisjoint(set(g.iloc[te])), 'database leaked across folds'
        model = factory().fit(X[tr], y[tr])
        out[te] = model.predict_proba(X[te])[:, 1]
    return out


df = load_dataset()
df = df[df['prompt_variant'] == 'v1_schema']
if df['disagreement'].notna().any():
    df = df.dropna(subset=['disagreement'])
df = df.reset_index(drop=True)
y = df['y'].values

scores = {
    'lgbm_A': oof_scores(df, TIER_A), 'lgbm_B': oof_scores(df, TIER_B),
    'logreg_A': oof_generic(df, TIER_A, make_logreg), 'logreg_B': oof_generic(df, TIER_B, make_logreg),
    'tree_A': oof_generic(df, TIER_A, make_tree), 'tree_B': oof_generic(df, TIER_B, make_tree),
}
boots = bootstrap(df, scores)
ne = df['b_error'].values == 0
rows = []
for k, s in scores.items():
    rows.append({'model': k, 'auroc': roc_auc_score(y, s), 'lo': np.percentile(boots[k], 2.5),
                 'hi': np.percentile(boots[k], 97.5), 'auroc_error_free': roc_auc_score(y[ne], s[ne])})
t = pd.DataFrame(rows)
t.to_csv('reports/alternatives.csv', index=False)
print(t.round(3).to_string(index=False))
print()
for a, b in [('logreg_A', 'lgbm_A'), ('tree_A', 'lgbm_A'), ('logreg_B', 'lgbm_B'), ('tree_B', 'lgbm_B')]:
    d = boots[a] - boots[b]
    print(a, 'minus', b, 'AUROC diff 95% CI:', np.percentile(d, [2.5, 97.5]).round(3))

# interpretability: standardized logistic coefficients and the tree, fitted on all data (explanation only)
lr = make_logreg().fit(df[TIER_B].values.astype(float), y)
coef = pd.Series(lr.named_steps['logisticregression'].coef_[0], index=TIER_B)
print()
print('LOGISTIC REGRESSION, LARGEST STANDARDIZED COEFFICIENTS (Tier B)')
print(coef.reindex(coef.abs().sort_values(ascending=False).index).head(8).round(3).to_string())
tree = make_tree().fit(df[TIER_B].values.astype(float), y)
print()
print(export_text(tree, feature_names=TIER_B))
plt.figure(figsize=(12, 5))
plot_tree(tree, feature_names=TIER_B, class_names=['correct', 'wrong'], filled=True, fontsize=8)
plt.savefig('figures/tree.png', dpi=200, bbox_inches='tight')
plt.close()
