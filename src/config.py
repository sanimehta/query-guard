import os
from pathlib import Path
from sqlalchemy.engine import URL

ROOT = Path(__file__).resolve().parents[1]
SPIDER = ROOT / 'data' / 'spider'
MODEL = 'qwen2.5-coder:3b'
SEED = 42
DB_URL = URL.create('postgresql+psycopg2',
                    username=os.environ.get('PGUSER', 'postgres'),
                    password=os.environ.get('PGPASSWORD'),
                    host=os.environ.get('PGHOST', 'localhost'),
                    port=5432, database='sqlguard')
