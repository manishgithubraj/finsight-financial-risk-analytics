"""
Loads the CSVs in data/raw/ into MySQL database `finsight`.
Run AFTER running sql/01_schema.sql in MySQL Workbench.

Usage (from project root):
    python python/02_load_to_mysql.py
You will be asked for your MySQL root password (it is not stored anywhere).
"""
import getpass
from pathlib import Path
import pandas as pd
from sqlalchemy import create_engine, text

RAW = Path(__file__).resolve().parents[1] / "data" / "raw"
HOST, PORT, USER, DB = "localhost", 3306, "root", "finsight"

password = getpass.getpass(f"MySQL password for {USER}@{HOST}: ")
from urllib.parse import quote_plus   # makes passwords with @ # / etc. safe inside the URL
engine = create_engine(f"mysql+pymysql://{USER}:{quote_plus(password)}@{HOST}:{PORT}/{DB}")

# order matters: parents before children (foreign keys)
order = ["customers", "payment_methods", "merchants", "accounts",
         "transactions", "transaction_details", "repayments"]

with engine.begin() as conn:
    conn.execute(text("SET FOREIGN_KEY_CHECKS = 0"))
    for t in reversed(order):
        conn.execute(text(f"TRUNCATE TABLE {t}"))
    conn.execute(text("SET FOREIGN_KEY_CHECKS = 1"))

for t in order:
    df = pd.read_csv(RAW / f"{t}.csv")
    df.to_sql(t, engine, if_exists="append", index=False, chunksize=10_000, method="multi")
    print(f"loaded {t:22s} {len(df):>8,} rows")

print("\nVerifying row counts inside MySQL:")
with engine.connect() as conn:
    for t in order:
        n = conn.execute(text(f"SELECT COUNT(*) FROM {t}")).scalar()
        print(f"  {t:22s} {n:>8,}")
