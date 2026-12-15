"""Create the olist database in MySQL and load the Kaggle CSVs into it.

Uses the admin (root) login from .env, because creating tables needs more
rights than the agent's read-only user has.

Run:  python db/load_data.py
"""

import os
import sys
import time
import zipfile

import pandas as pd
import pymysql

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from agent.config import settings  # noqa: E402

ZIP_PATH = "data/olist.zip"

# Load order matters: a table must be loaded after the tables it points to.
TABLES = [
    ("customers", "olist_customers_dataset.csv"),
    ("sellers", "olist_sellers_dataset.csv"),
    ("product_category_translation", "product_category_name_translation.csv"),
    ("products", "olist_products_dataset.csv"),
    ("orders", "olist_orders_dataset.csv"),
    ("order_items", "olist_order_items_dataset.csv"),
    ("order_payments", "olist_order_payments_dataset.csv"),
    ("order_reviews", "olist_order_reviews_dataset.csv"),
]
ZIP_CODE_COLUMNS = ["customer_zip_code_prefix", "seller_zip_code_prefix"]
BATCH = 5000


def read_csv(z: zipfile.ZipFile, name: str) -> pd.DataFrame:
    df = pd.read_csv(z.open(name), dtype={c: str for c in ZIP_CODE_COLUMNS})
    for col in df.columns:
        if col in ZIP_CODE_COLUMNS:
            df[col] = df[col].str.zfill(5)  # keep leading zeros, e.g. 01310
    # MySQL needs None, not NaN, for missing values.
    return df.astype(object).where(df.notna(), None)


def run_sql_file(cur, path: str) -> None:
    # Drop comment lines first, since a comment may contain a semicolon.
    with open(path, encoding="utf-8") as f:
        code = "\n".join(line for line in f if not line.strip().startswith("--"))
    for statement in code.split(";"):
        if statement.strip():
            cur.execute(statement)


def main() -> None:
    conn = pymysql.connect(host=settings.mysql_host, port=settings.mysql_port,
                           user=settings.mysql_admin_user,
                           password=settings.mysql_admin_password,
                           charset="utf8mb4", autocommit=False)
    with conn.cursor() as cur:
        print("Creating schema...")
        run_sql_file(cur, "db/schema.sql")
        conn.commit()

        with zipfile.ZipFile(ZIP_PATH) as z:
            for table, csv_name in TABLES:
                start = time.time()
                df = read_csv(z, csv_name)
                cols = ", ".join(df.columns)
                marks = ", ".join(["%s"] * len(df.columns))
                sql = f"INSERT INTO {table} ({cols}) VALUES ({marks})"
                rows = df.values.tolist()
                for i in range(0, len(rows), BATCH):
                    cur.executemany(sql, rows[i:i + BATCH])
                conn.commit()
                print(f"  {table:<30} {len(rows):>7} rows  {time.time() - start:5.1f}s")

        print("Creating read-only user...")
        cur.execute("CREATE USER IF NOT EXISTS %s@'localhost' IDENTIFIED BY %s",
                    (settings.mysql_user, settings.mysql_password))
        cur.execute(f"GRANT SELECT, SHOW VIEW ON olist.* TO '{settings.mysql_user}'@'localhost'")
        cur.execute("FLUSH PRIVILEGES")
        conn.commit()
    conn.close()
    print("Done.")


if __name__ == "__main__":
    main()
