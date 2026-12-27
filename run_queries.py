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

    os.makedirs("outputs", exist_ok=True)

    # Execute queries and save each result
    for q_name, sql_query in sorted(queries.items()):
        df = pd.read_sql_query(sql_query, conn)
        query_number = q_name.split("_", 1)[0]
        output_path = os.path.join("outputs", f"sql_{query_number}.csv")
        df.to_csv(output_path, index=False)
        print(f"Saved {len(df)} rows to {output_path}")

        if q_name == "q09_features":
            df.to_csv("outputs/subscriber_features.csv", index=False)

    conn.close()

if __name__ == "__main__":
    run_queries()
