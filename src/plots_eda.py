import matplotlib
matplotlib.use('Agg')
import pandas as pd
import seaborn as sns
import matplotlib.pyplot as plt
from src.db import engine


def main():
    q = pd.read_sql('SELECT * FROM mv_error_by_qtype', engine)
    plt.figure(figsize=(7, 4))
    sns.barplot(data=q, x='qtype', y='wrong_rate', color='steelblue')
    plt.ylabel('share of wrong queries'); plt.xlabel('query type')
    plt.savefig('figures/eda_qtype.png', dpi=200, bbox_inches='tight'); plt.close()

    d = pd.read_sql("SELECT * FROM mv_error_by_db WHERE prompt_variant = 'v1_schema'", engine)
    d = d.sort_values('wrong_rate')
    plt.figure(figsize=(7, 5))
    sns.barplot(data=d, y='db_id', x='wrong_rate', color='steelblue')
    plt.savefig('figures/eda_db.png', dpi=200, bbox_inches='tight'); plt.close()


if __name__ == '__main__':
    main()
