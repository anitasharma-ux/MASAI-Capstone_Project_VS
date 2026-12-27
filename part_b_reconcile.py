# part_b_reconcile.py
# NOTE on Rounding and Numerical Comparison:
# SQLite rounds halves away from zero (e.g., 15.625 becomes 15.63),
# whereas pandas uses round-to-even (e.g., 15.625 becomes 15.62).
# To accommodate this, comparison checks use a custom tolerance of abs(a - b) <= 0.01 + 1e-9.

import os
import time
import sqlite3
import numpy as np
import pandas as pd
import duckdb

def run_reconciliation():
    db_path = "data/care.db"
    conn = sqlite3.connect(db_path)
    conn.execute("PRAGMA foreign_keys = ON;")

    # -----------------------------------------------------
    # 0. Helper to load clean DataFrames directly for Python emulation
    # -----------------------------------------------------
    plans = pd.read_csv("data/plans.csv")
    subscribers = pd.read_csv("data/clean/subscribers.csv")
    subscribers["autopay"] = subscribers["autopay"].map({"Yes": 1, "No": 0})

    agents = pd.read_csv("data/agents.csv")
    tickets = pd.read_csv("data/clean/tickets.csv")
    tickets["resolution_hours"] = pd.to_numeric(tickets["resolution_hours"], errors="coerce")

    monthly_usage = pd.read_csv("data/clean/monthly_usage.csv")

    # -----------------------------------------------------
    # 1. Compute Q01 Unpaged row count
    # -----------------------------------------------------
    q01_unpaged_sql = """
    SELECT subscriber_id, name, city, monthly_charges_inr
    FROM subscribers
    WHERE city IN ('Delhi', 'Pune')
      AND monthly_charges_inr BETWEEN 600 AND 900
      AND name LIKE 'A%'
    """
    df_q01_unpaged = pd.read_sql_query(q01_unpaged_sql, conn)
    q01_count = len(df_q01_unpaged)
    os.makedirs("outputs", exist_ok=True)
    with open("outputs/q01_unpaged_rows.txt", "w", encoding="utf-8") as f:
        f.write(str(q01_count))
    print(f"Q01 unpaged count: {q01_count} written to outputs/q01_unpaged_rows.txt")

    # -----------------------------------------------------
    # 2. Timing benchmarks for Q07 and Q08 across SQL, Pandas, and DuckDB
    # -----------------------------------------------------
    q07_sql = """
    WITH ranked AS (
        SELECT
            city,
            subscriber_id,
            monthly_charges_inr,
            ROW_NUMBER() OVER (PARTITION BY city ORDER BY monthly_charges_inr DESC, subscriber_id ASC) AS row_num,
            RANK() OVER (PARTITION BY city ORDER BY monthly_charges_inr DESC) AS rnk,
            DENSE_RANK() OVER (PARTITION BY city ORDER BY monthly_charges_inr DESC) AS dense_rnk,
            AVG(monthly_charges_inr) OVER (PARTITION BY city) AS city_avg_charges_inr
        FROM subscribers
    )
    SELECT city, subscriber_id, monthly_charges_inr, row_num, rnk, dense_rnk, city_avg_charges_inr
    FROM ranked WHERE row_num <= 3 ORDER BY city ASC, row_num ASC;
    """

    q08_sql = """
    WITH monthly_pivot AS (
        SELECT
            subscriber_id,
            SUM(CASE WHEN month = '2026-09' THEN data_gb ELSE 0 END) AS usage_sep_gb,
            SUM(CASE WHEN month = '2026-10' THEN data_gb ELSE 0 END) AS usage_oct_gb
        FROM monthly_usage
        GROUP BY subscriber_id
    ),
    moving_avg_cte AS (
        SELECT
            subscriber_id,
            month,
            data_gb,
            AVG(data_gb) OVER (
                PARTITION BY subscriber_id
                ORDER BY month ASC
                ROWS BETWEEN 2 PRECEDING AND CURRENT ROW
            ) AS usage_3m_avg_gb
        FROM monthly_usage
    )
    SELECT
        p.subscriber_id,
        p.usage_oct_gb,
        p.usage_sep_gb,
        ROUND(((p.usage_oct_gb - p.usage_sep_gb) / NULLIF(p.usage_sep_gb, 0.0)) * 100.0, 2) AS usage_change_pct,
        ROUND(m.usage_3m_avg_gb, 2) AS usage_3m_avg_gb
    FROM monthly_pivot p
    INNER JOIN moving_avg_cte m ON p.subscriber_id = m.subscriber_id AND m.month = '2026-10'
    ORDER BY p.subscriber_id ASC;
    """

    # A. SQLite timings
    t0 = time.perf_counter()
    df_q07_sqlite = pd.read_sql_query(q07_sql, conn)
    t_q07_sqlite = time.perf_counter() - t0

    t0 = time.perf_counter()
    df_q08_sqlite = pd.read_sql_query(q08_sql, conn)
    t_q08_sqlite = time.perf_counter() - t0

    # B. Pandas translations and timings
    # Pandas Q07
    t0 = time.perf_counter()
    df_temp = subscribers[["city", "subscriber_id", "monthly_charges_inr"]].copy()
    df_temp = df_temp.sort_values(by=["city", "monthly_charges_inr", "subscriber_id"], ascending=[True, False, True])
    df_temp["row_num"] = df_temp.groupby("city").cumcount() + 1
    df_temp["rnk"] = df_temp.groupby("city")["monthly_charges_inr"].rank(method="min", ascending=False).astype(int)
    df_temp["dense_rnk"] = df_temp.groupby("city")["monthly_charges_inr"].rank(method="dense", ascending=False).astype(int)
    df_temp["city_avg_charges_inr"] = df_temp.groupby("city")["monthly_charges_inr"].transform("mean")
    df_q07_pandas = df_temp[df_temp["row_num"] <= 3].copy().reset_index(drop=True)
    t_q07_pandas = time.perf_counter() - t0

    # Pandas Q08
    t0 = time.perf_counter()
    pivoted = monthly_usage.pivot(index="subscriber_id", columns="month", values="data_gb").reset_index()
    pivoted["usage_sep_gb"] = pivoted["2026-09"].fillna(0.0)
    pivoted["usage_oct_gb"] = pivoted["2026-10"].fillna(0.0)
    pivoted["usage_change_pct"] = ((pivoted["usage_oct_gb"] - pivoted["usage_sep_gb"]) / pivoted["usage_sep_gb"].replace(0.0, np.nan)) * 100.0
    pivoted["usage_change_pct"] = pivoted["usage_change_pct"].round(2)

    usage_sorted = monthly_usage.sort_values(by=["subscriber_id", "month"]).copy()
    usage_sorted["usage_3m_avg_gb"] = usage_sorted.groupby("subscriber_id")["data_gb"].transform(lambda x: x.rolling(3, min_periods=1).mean())
    oct_avg = usage_sorted[usage_sorted["month"] == "2026-10"][["subscriber_id", "usage_3m_avg_gb"]].copy()
    oct_avg["usage_3m_avg_gb"] = oct_avg["usage_3m_avg_gb"].round(2)

    df_q08_pandas = pd.merge(pivoted[["subscriber_id", "usage_oct_gb", "usage_sep_gb", "usage_change_pct"]], oct_avg, on="subscriber_id").sort_values("subscriber_id").reset_index(drop=True)
    t_q08_pandas = time.perf_counter() - t0

    # C. DuckDB timings
    # Register DataFrames with DuckDB
    duckdb.register("subscribers", subscribers)
    duckdb.register("monthly_usage", monthly_usage)

    t0 = time.perf_counter()
    df_q07_duck = duckdb.sql(q07_sql).df()
    t_q07_duck = time.perf_counter() - t0

    t0 = time.perf_counter()
    df_q08_duck = duckdb.sql(q08_sql).df()
    t_q08_duck = time.perf_counter() - t0

    # Save Timings Comparison Report
    comparison_rows = [
        ["sqlite", "q07", t_q07_sqlite],
        ["sqlite", "q08", t_q08_sqlite],
        ["pandas", "q07", t_q07_pandas],
        ["pandas", "q08", t_q08_pandas],
        ["duckdb", "q07", t_q07_duck],
        ["duckdb", "q08", t_q08_duck]
    ]
    df_comp = pd.DataFrame(comparison_rows, columns=["engine", "query", "seconds"])
    df_comp.to_csv("outputs/engine_comparison.csv", index=False)

    # -----------------------------------------------------
    # 3. Emulate other queries in pandas for reconciliation
    # -----------------------------------------------------
    # Pandas Q02
    merged_s_p = pd.merge(plans, subscribers, on="plan_id")
    df_q02_pandas = merged_s_p.groupby("plan_id").agg(
        subscribers=("subscriber_id", "count"),
        avg_charges_inr=("monthly_charges_inr", "mean"),
        churn_rate_pct=("churned", lambda x: x.mean() * 100.0)
    ).reset_index().sort_values("plan_id").reset_index(drop=True)

    # Pandas Q03
    df_q03_pandas = pd.merge(plans, subscribers, on="plan_id", how="left").groupby(["plan_id", "plan_name"]).agg(
        subscribers=("subscriber_id", "count")
    ).reset_index().sort_values("plan_id").reset_index(drop=True)

    # Pandas Q05
    billing_subs = set(tickets[tickets["category"] == "billing"]["subscriber_id"].unique())
    router_subs = set(tickets[tickets["category"] == "router"]["subscriber_id"].unique())

    n_union_all = len(tickets[tickets["category"] == "billing"]["subscriber_id"].unique()) + len(tickets[tickets["category"] == "router"]["subscriber_id"].unique())
    # Wait, SQLite Union All counts duplicate listings across categories of unique subs if present. Let's make sure it matches SQLite sets exactly:
    # In SQL, the query uses: (SELECT DISTINCT subscriber_id FROM tickets WHERE category = 'billing')
    # So the UNION ALL of billing_subs and router_subs as collections has length = len(billing_subs) + len(router_subs).
    p_union_all = len(billing_subs) + len(router_subs)
    p_union = len(billing_subs | router_subs)
    p_intersect = len(billing_subs & router_subs)
    p_billing_only = len(billing_subs - router_subs)
    df_q05_pandas = pd.DataFrame([{
        "n_union_all": p_union_all,
        "n_union": p_union,
        "n_intersect": p_intersect,
        "n_billing_only": p_billing_only
    }])

    # -----------------------------------------------------
    # 4. Compare SQLite outputs with equivalents
    # -----------------------------------------------------
    def custom_equal(df_sql, df_other):
        if df_sql.shape != df_other.shape:
            return False

        # Re-align columns and index
        df_sql = df_sql.reset_index(drop=True)
        df_other = df_other[df_sql.columns].reset_index(drop=True)

        for col in df_sql.columns:
            s_col = df_sql[col]
            o_col = df_other[col]
            if pd.api.types.is_numeric_dtype(s_col.dtype) and pd.api.types.is_numeric_dtype(o_col.dtype):
                # Apply the specific numeric tolerance check: abs(a - b) <= 0.01 + 1e-9
                diff = (s_col - o_col).abs()
                if not (diff <= 0.01 + 1e-9).all():
                    return False
            else:
                if not (s_col.astype(str) == o_col.astype(str)).all():
                    return False
        return True

    # Load SQL references
    df_q02_sql = pd.read_sql_query(queries["q02_plan_summary"], conn)
    df_q03_sql = pd.read_sql_query(queries["q03_plan_leftjoin"], conn)
    df_q05_sql = pd.read_sql_query(queries["q05_set_operations"], conn)
    df_q07_sql = pd.read_sql_query(queries["q07_top_per_city"], conn)
    df_q08_sql = pd.read_sql_query(queries["q08_usage_trend"], conn)

    # Reconciliations
    recon_rows = [
        ["q02", "pandas", len(df_q02_sql), len(df_q02_pandas), "true" if custom_equal(df_q02_sql, df_q02_pandas) else "false"],
        ["q03", "pandas", len(df_q03_sql), len(df_q03_pandas), "true" if custom_equal(df_q03_sql, df_q03_pandas) else "false"],
        ["q05", "pandas", len(df_q05_sql), len(df_q05_pandas), "true" if custom_equal(df_q05_sql, df_q05_pandas) else "false"],
        ["q07", "pandas", len(df_q07_sql), len(df_q07_pandas), "true" if custom_equal(df_q07_sql, df_q07_pandas) else "false"],
        ["q08", "pandas", len(df_q08_sql), len(df_q08_pandas), "true" if custom_equal(df_q08_sql, df_q08_pandas) else "false"],
        ["q07", "duckdb", len(df_q07_sql), len(df_q07_duck), "true" if custom_equal(df_q07_sql, df_q07_duck) else "false"]
    ]

    df_recon = pd.DataFrame(recon_rows, columns=["query", "engine", "rows_sql", "rows_other", "match"])
    df_recon.to_csv("outputs/sql_pandas_reconciliation.csv", index=False)
    print("Reconciliation finished successfully!")
    conn.close()

if __name__ == "__main__":
    # Read queries structure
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

    run_reconciliation()
