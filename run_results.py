"""CodeBench entry point. Run: python run_results.py
Install: python -m pip install numpy pandas scikit-learn matplotlib
Uses bundled archived predictions and SQL dump; no database or LLM needed.
"""
from pathlib import Path
import os
import pandas as pd
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from sklearn.metrics import roc_curve, roc_auc_score
from src.simple_baselines import main as reproduce

ROOT = Path(__file__).resolve().parent

def main():
    os.chdir(ROOT)
    out = ROOT / 'demo_results'
    out.mkdir(exist_ok=True)
    df = pd.read_csv('reports/oof.csv')
    print(f'Primary queries: {len(df)} | Wrong: {df.y.sum()} | Wrong rate: {df.y.mean():.1%}', flush=True)
    print('\nRecomputing archived-prediction metrics and supplemental baselines...', flush=True)
    reproduce()
    metrics = pd.read_csv('reports/simple_baselines.csv')
    metrics.to_csv(out / 'recomputed_metrics.csv', index=False)
    print('\nArchived full evaluation (not retrained):')
    print(pd.read_csv('reports/results.csv').round(3).to_string(index=False))
    print('\nArchived alternative models:')
    print(pd.read_csv('reports/alternatives.csv').round(3).to_string(index=False))
    fig, ax = plt.subplots(figsize=(7, 5))
    for key in ['lgbm_A', 'lgbm_B']:
        fpr, tpr, _ = roc_curve(df.y, df[key])
        ax.plot(fpr, tpr, label=f'{key}: {roc_auc_score(df.y, df[key]):.3f}')
    ax.plot([0,1],[0,1],'--', color='gray'); ax.set(xlabel='False positive rate', ylabel='True positive rate', title='ROC from archived out-of-fold predictions'); ax.legend(); fig.tight_layout(); fig.savefig(out/'roc.png', dpi=160); plt.close(fig)
    fig, ax = plt.subplots(figsize=(8, 5))
    ax.barh(metrics.name, metrics.auroc); ax.set(xlim=(0,1), xlabel='AUROC', title='Recomputed model and baseline comparison'); fig.tight_layout(); fig.savefig(out/'auroc.png', dpi=160); plt.close(fig)
    print(f'\nResults and plots saved to {out}')
    print('Original report figures are available in figures/. No models were retrained.')

if __name__ == '__main__':
    main()
