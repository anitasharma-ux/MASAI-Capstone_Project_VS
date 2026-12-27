# run_queries.py

import os
import sqlite3
import pandas as pd

def run_queries():
    db_path = "data/care.db"
    conn = sqlite3.connect(db_path)
    # Force foreign keys
    conn.execute("PRAGMA foreign_keys = ON;")

    # Read and parse queries.sql
    with open("queries.sql", "r", encoding="utf-8") as f:
        content = f.read()

    queries = {}
    current_name = None
    current_sql = []

    for line in content.splitlines():
        if line.startswith("-- name:"):
            if current_name:
                queries[current_name] = "\n".join(current_sql).strip()
            current_name = line.split("-- name:")[-1].strip()
            current_sql = []
        else:
            current_sql.append(line)
    if current_name:
        queries[current_name] = "\n".join(current_sql).strip()

    # Try to find interactive display or use print
    try:
        from IPython.display import display as ipy_display
        has_display = True
    except ImportError:
        has_display = False

    # Execute queries
    for q_name, sql_query in sorted(queries.items()):
        print(f"\n=== Executing query: {q_name} ===")
        df = pd.read_sql_query(sql_query, conn)
        if has_display:
            ipy_display(df.head(5))
        else:
            print(df.head(5).to_string())

        if q_name == "q09_features":
            os.makedirs("outputs", exist_ok=True)
            df.to_csv("outputs/subscriber_features.csv", index=False)
            print(f"Saved {len(df)} rows to outputs/subscriber_features.csv")

    conn.close()

if __name__ == "__main__":
    run_queries()
