import numpy as np
import pandas as pd
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from scipy.stats import chi2_contingency, mannwhitneyu
from src.baselines import load_dataset

df = load_dataset()
df = df[df['prompt_variant'] == 'v1_schema'].reset_index(drop=True)

# 1. wrong rate by number of joins
df['join_bucket'] = df['n_joins'].clip(upper=3).map({0: '0', 1: '1', 2: '2', 3: '3+'})
g = df.groupby('join_bucket')['y'].agg(['mean', 'count']).reindex(['0', '1', '2', '3+'])
print('WRONG RATE BY NUMBER OF JOINS')
print(g.round(3))
chi2, p, _, _ = chi2_contingency(pd.crosstab(df['join_bucket'], df['y']))
print('chi-square joins vs wrong: chi2 = %.1f, p = %.2g' % (chi2, p))
fig, ax = plt.subplots(figsize=(5, 3.5))
ax.bar(g.index, g['mean'], color='steelblue')
for i, (m, n) in enumerate(zip(g['mean'], g['count'])):
    ax.text(i, m + 0.01, 'n=%d' % n, ha='center', fontsize=8)
ax.set_xlabel('number of joins'); ax.set_ylabel('share of wrong queries'); ax.set_ylim(0, 1)
fig.savefig('figures/eda_joins.png', dpi=200, bbox_inches='tight'); plt.close(fig)

# 2. wrong rate by self-consistency disagreement (how many of 3 samples differ)
d2 = df.dropna(subset=['disagreement']).copy()
d2['level'] = (d2['disagreement'] * 3).round().astype(int)
g2 = d2.groupby('level')['y'].agg(['mean', 'count'])
print()
print('WRONG RATE BY NUMBER OF SAMPLES THAT DISAGREE (0 to 3)')
print(g2.round(3))
chi2, p, _, _ = chi2_contingency(pd.crosstab(d2['level'], d2['y']))
print('chi-square disagreement vs wrong: chi2 = %.1f, p = %.2g' % (chi2, p))
fig, ax = plt.subplots(figsize=(5, 3.5))
ax.bar([str(i) + ' of 3' for i in g2.index], g2['mean'], color='steelblue')
for i, (m, n) in enumerate(zip(g2['mean'], g2['count'])):
    ax.text(i, m + 0.01, 'n=%d' % n, ha='center', fontsize=8)
ax.set_xlabel('sampled answers that differ from the main answer'); ax.set_ylabel('share of wrong queries'); ax.set_ylim(0, 1)
fig.savefig('figures/eda_selfcons.png', dpi=200, bbox_inches='tight'); plt.close(fig)

# 3. mean token log-probability, correct vs wrong
fig, ax = plt.subplots(figsize=(5, 3.5))
for label, color, name in [(0, 'steelblue', 'correct'), (1, 'indianred', 'wrong')]:
    ax.hist(df.loc[df['y'] == label, 'mean_logprob'].dropna(), bins=30, alpha=0.6, density=True, color=color, label=name)
ax.set_xlabel('mean token log-probability'); ax.set_ylabel('density'); ax.legend()
fig.savefig('figures/eda_logprob.png', dpi=200, bbox_inches='tight'); plt.close(fig)

# 4. wrong vs correct: medians and Mann-Whitney tests
rows = []
for col in ['n_joins', 'n_tables', 'sql_len', 'plan_steps', 'mean_logprob']:
    a = df.loc[df['y'] == 1, col].dropna()
    b = df.loc[df['y'] == 0, col].dropna()
    u, p = mannwhitneyu(a, b, alternative='two-sided')
    rows.append({'feature': col, 'median_correct': b.median(), 'median_wrong': a.median(),
                 'prob_wrong_higher': u / (len(a) * len(b)), 'p_value': p})
t = pd.DataFrame(rows)
t.to_csv('reports/eda_stats.csv', index=False)
print()
print('WRONG VS CORRECT QUERIES (Mann-Whitney U)')
print(t.round(4).to_string(index=False))
