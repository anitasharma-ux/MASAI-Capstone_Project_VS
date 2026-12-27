import os
import sqlite3
import csv
import pandas as pd

def build_database():
    db_dir = "data"
    os.makedirs(db_dir, exist_ok=True)
    db_path = os.path.join(db_dir, "care.db")

    # Connect to sqlite and enforce foreign keys
    conn = sqlite3.connect(db_path)
    conn.execute("PRAGMA foreign_keys = ON;")
    cursor = conn.cursor()

    # Load schema.sql and execute
    with open("schema.sql", "r", encoding="utf-8") as sf:
        schema_script = sf.read()
    cursor.executescript(schema_script)
    conn.commit()

    # 1. Populate plans
    plans_df = pd.read_csv("data/plans.csv")
    plans_df.to_sql("plans", conn, if_exists="append", index=False)

    # 2. Populate subscribers (excluding booking bookkeeping columns)
    subs_df = pd.read_csv("data/clean/subscribers.csv")
    # Map autopay text to 1/0 integers
    subs_df["autopay"] = subs_df["autopay"].map({"Yes": 1, "No": 0})

    # Remove the extra imputed/mismatch helper flags
    bookkeeping_cols = [
        "tenure_months_imputed",
        "monthly_charges_inr_imputed",
        "support_calls_30d_imputed",
        "billing_mismatch",
        "signup_date_invalid"
    ]
    subs_db_df = subs_df.drop(columns=bookkeeping_cols, errors="ignore").copy()
    subs_db_df.to_sql("subscribers", conn, if_exists="append", index=False)

    # 3. Populate agents
    agents_df = pd.read_csv("data/agents.csv")
    agents_df.to_sql("agents", conn, if_exists="append", index=False)

    # 4. Populate tickets
    tickets_df = pd.read_csv("data/clean/tickets.csv")
    tickets_df["resolution_hours"] = pd.to_numeric(tickets_df["resolution_hours"], errors="coerce")
    tickets_df.to_sql("tickets", conn, if_exists="append", index=False)

    # 5. Populate monthly_usage
    usage_df = pd.read_csv("data/clean/monthly_usage.csv")
    usage_df.to_sql("monthly_usage", conn, if_exists="append", index=False)

    # Fetch and record initial row counts
    tables = ["plans", "subscribers", "agents", "tickets", "monthly_usage"]
    counts = []
    for table in tables:
        cursor.execute(f"SELECT COUNT(*) FROM {table};")
        row_count = cursor.fetchone()[0]
        counts.append((table, row_count))

    os.makedirs("outputs", exist_ok=True)
    with open("outputs/db_counts.csv", "w", newline="", encoding="utf-8") as f:
        writer = csv.writer(f)
        writer.writerow(["table", "rows"])
        writer.writerows(counts)

    # Define Constraint Testing
    tests_results = []

    # Helper to test invalid SQL queries
    def test_constraint(test_name, query, params=()):
        try:
            cursor.execute("SAVEPOINT sp;")
            cursor.execute(query, params)
            cursor.execute("RELEASE sp;")
            tests_results.append([test_name, "false", "No exception raised"])
        except sqlite3.IntegrityError as e:
            cursor.execute("ROLLBACK TO sp;")
            tests_results.append([test_name, "true", str(e)])

    # Test 1: fk_unknown_plan (subscriber with invalid plan_id)
    test_constraint(
        "fk_unknown_plan",
        """INSERT INTO subscribers (subscriber_id, name, phone, city, plan_id, contract, tenure_months,
                                  monthly_charges_inr, autopay, retention_offer_declined, churned)
           VALUES ('S9991', 'Test Sub', '9999999991', 'Delhi', 'P99', 'month-to-month', 12, 499.0, 0, 0, 0);"""
    )

    # Test 2: pk_duplicate (insert a duplicate key S0001)
    test_constraint(
        "pk_duplicate",
        """INSERT INTO subscribers (subscriber_id, name, phone, city, plan_id, contract, tenure_months,
                                  monthly_charges_inr, autopay, retention_offer_declined, churned)
           VALUES ('S0001', 'Duplicate Sub', '9999999992', 'Delhi', 'P01', 'month-to-month', 12, 499.0, 0, 0, 0);"""
    )

    # Test 3: unique_phone (insert subscriber reusing an existing phone number)
    # S0001 exists with its specific phone number; let's query S0001's phone to ensure reuse.
    cursor.execute("SELECT phone FROM subscribers WHERE subscriber_id = 'S0001';")
    existing_phone = cursor.fetchone()[0]
    test_constraint(
        "unique_phone",
        """INSERT INTO subscribers (subscriber_id, name, phone, city, plan_id, contract, tenure_months,
                                  monthly_charges_inr, autopay, retention_offer_declined, churned)
           VALUES ('S9992', 'Phone Clash', ?, 'Delhi', 'P01', 'month-to-month', 12, 499.0, 0, 0, 0);""",
        (existing_phone,)
    )

    # Test 4: not_null_name (insert a subscriber with a NULL name)
    test_constraint(
        "not_null_name",
        """INSERT INTO subscribers (subscriber_id, name, phone, city, plan_id, contract, tenure_months,
                                  monthly_charges_inr, autopay, retention_offer_declined, churned)
           VALUES ('S9993', NULL, '9999999993', 'Delhi', 'P01', 'month-to-month', 12, 499.0, 0, 0, 0);"""
    )

    # Test 5: fk_unknown_subscriber (insert ticket for non-existent subscriber S9999)
    test_constraint(
        "fk_unknown_subscriber",
        """INSERT INTO tickets (ticket_id, subscriber_id, created_at, category, channel, priority, city, agent_id, text)
           VALUES ('T9999', 'S9999', '2026-08-02T10:00:00', 'billing', 'call', 'Low', 'Delhi', 'A01', 'Query text');"""
    )

    # Test 6: defaults (insert subscriber without country or support_calls_30d)
    try:
        cursor.execute("SAVEPOINT sp_defaults;")
        cursor.execute(
            """INSERT INTO subscribers (subscriber_id, name, phone, city, plan_id, contract, tenure_months,
                                      monthly_charges_inr, autopay, retention_offer_declined, churned)
               VALUES ('S9994', 'Default User', '9999999994', 'Delhi', 'P01', 'month-to-month', 12, 499.0, 0, 0, 0);"""
        )
        # Read back defaults
        cursor.execute("SELECT country, support_calls_30d FROM subscribers WHERE subscriber_id = 'S9994';")
        country_val, support_calls = cursor.fetchone()
        tests_results.append(["defaults", "false", f"country={country_val};support_calls_30d={support_calls}"])
        cursor.execute("ROLLBACK TO sp_defaults;")
    except Exception as e:
        tests_results.append(["defaults", "true", str(e)])

    # Save tests results to outputs/constraint_tests.csv
    with open("outputs/constraint_tests.csv", "w", newline="", encoding="utf-8") as f:
        writer = csv.writer(f)
        writer.writerow(["test", "raised", "message"])
        writer.writerows(tests_results)

    conn.close()
    print("Database constructed, loaded, and constraints validated successfully!")

if __name__ == "__main__":
    build_database()