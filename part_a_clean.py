import csv
import os
import pandas as pd

MISSING_VALUES = {"", "NA", "null", "None"}

def  clean_subscibers():
    

def is_missing(text):
    """Check if a value is empty or a missing placeholder after trimming spaces."""
    return text.strip() in MISSING_VALUES


def to_number(text):
    """Convert text to a float number, or return None if it's not a valid number."""
    try:
        return float(text.strip())
    except ValueError:
        return None


def main():
    # 1. Load valid plan_ids from plans.csv
    valid_plans = set()
    with open("data/plans.csv", "r", encoding="utf-8") as f:
        for row in csv.DictReader(f):
            valid_plans.add(row["plan_id"].strip())

    # 2. Load all rows from raw_subscribers.csv
    with open("data/raw_subscribers.csv", "r", encoding="utf-8") as f:
        rows = list(csv.DictReader(f))

    # Counters for all 14 checks
    raw_rows = len(rows)
    exact_duplicate_rows = 0
    key_duplicate_rows_after_exact = 0

    missing_tenure_months = 0
    missing_monthly_charges_inr = 0
    missing_support_calls_30d = 0
    missing_plan_id = 0

    tenure_out_of_range = 0
    monthly_charges_not_positive = 0
    billing_total_mismatch = 0
    unparseable_signup_date = 0
    unknown_plan_id = 0

    distinct_contracts = set()
    distinct_cities = set()

    seen_exact_rows = set()
    seen_subscriber_ids = set()

    # 3. Loop through every subscriber row one by one
    for row in rows:
        # Check exact duplicates
        row_signature = tuple(row.items())
        if row_signature in seen_exact_rows:
            exact_duplicate_rows += 1
        else:
            seen_exact_rows.add(row_signature)
            # Only check subscriber_id duplicates on non-exact duplicate rows
            sub_id = row["subscriber_id"]
            if sub_id in seen_subscriber_ids:
                key_duplicate_rows_after_exact += 1
            else:
                seen_subscriber_ids.add(sub_id)

        # Check missing values
        if is_missing(row["tenure_months"]):
            missing_tenure_months += 1
        if is_missing(row["monthly_charges_inr"]):
            missing_monthly_charges_inr += 1
        if is_missing(row["support_calls_30d"]):
            missing_support_calls_30d += 1
        if is_missing(row["plan_id"]):
            missing_plan_id += 1

        # Check numbers and ranges
        tenure = to_number(row["tenure_months"])
        monthly = to_number(row["monthly_charges_inr"])
        total = to_number(row["total_billed_inr"])

        tenure_in_range = False
        if tenure is not None:
            if 1 <= tenure <= 72:
                tenure_in_range = True
            else:
                tenure_out_of_range += 1

        if monthly is not None and monthly <= 0:
            monthly_charges_not_positive += 1

        # Check billing mismatch (only when tenure is 1..72 and charges are positive)
        if tenure_in_range and monthly is not None and monthly > 0 and total is not None and total > 0:
            expected = tenure * monthly
            if abs(total - expected) > 0.01:
                billing_total_mismatch += 1

        # Check date using pandas to_datetime (as required by instructions)
        if pd.isna(pd.to_datetime(row["signup_date"].strip(), errors="coerce")):
            unparseable_signup_date += 1

        # Check unknown plan_id (only for non-missing plan_ids)
        plan = row["plan_id"].strip()
        if not is_missing(plan) and plan not in valid_plans:
            unknown_plan_id += 1

        # Track raw distinct strings (keeping spaces and capitalization)
        distinct_contracts.add(row["contract"])
        distinct_cities.add(row["city"])

    # 4. Save all 14 results in the exact required order
    results = [
        ("raw_rows", raw_rows),
        ("exact_duplicate_rows", exact_duplicate_rows),
        ("key_duplicate_rows_after_exact", key_duplicate_rows_after_exact),
        ("missing_tenure_months", missing_tenure_months),
        ("missing_monthly_charges_inr", missing_monthly_charges_inr),
        ("missing_support_calls_30d", missing_support_calls_30d),
        ("missing_plan_id", missing_plan_id),
        ("tenure_out_of_range", tenure_out_of_range),
        ("monthly_charges_not_positive", monthly_charges_not_positive),
        ("billing_total_mismatch", billing_total_mismatch),
        ("unparseable_signup_date", unparseable_signup_date),
        ("unknown_plan_id", unknown_plan_id),
        ("contract_distinct_raw", len(distinct_contracts)),
        ("city_district_raw", len(distinct_cities)),
    ]

    os.makedirs("outputs", exist_ok=True)
    with open("outputs/audit_report.csv", "w", newline="", encoding="utf-8") as f:
        writer = csv.writer(f)
        writer.writerow(["check", "value"])
        writer.writerows(results)

    print("Saved outputs/audit_report.csv successfully!")


if __name__ == "__main__":
    main()