import os
import re
import csv
import json
import hashlib
import random
import pandas as pd
import numpy as np
from schema_check import SCHEMA, validate_record, safe_int, safe_float

def run_clean_pipeline():
    os.makedirs("data/clean", exist_ok=True)
    os.makedirs("outputs", exist_ok=True)

    # ==========================================
    # 1. READ RAW DATA
    # ==========================================
    df_raw = pd.read_csv("data/raw_subscribers.csv", dtype=str, keep_default_na=False)
    plans_df = pd.read_csv("data/plans.csv", dtype=str)
    known_plans = set(plans_df["plan_id"].tolist())

    # ==========================================
    # 2. AUDIT STEP (BEFORE CLEANING)
    # ==========================================
    missing_indicators = {"", "NA", "null", "None"}

    rows_count = len(df_raw)

    # Exact duplicate rows
    exact_duplicate_rows = int(df_raw.duplicated(keep="first").sum())

    # Deduplicate exact first to compute key duplicate counts
    df_unique_exact = df_raw.drop_duplicates(keep="first")
    key_duplicate_rows_after_exact = int(df_unique_exact.duplicated(subset=["subscriber_id"], keep="first").sum())

    # Missing checks (trimming and standard missing sets)
    def is_missing_val(val):
        if val is None:
            return True
        return str(val).strip() in missing_indicators

    missing_tenure = int(df_raw["tenure_months"].apply(is_missing_val).sum())
    missing_charges = int(df_raw["monthly_charges_inr"].apply(is_missing_val).sum())
    missing_calls = int(df_raw["support_calls_30d"].apply(is_missing_val).sum())
    missing_plan_id = int(df_raw["plan_id"].apply(is_missing_val).sum())

    contract_distinct_raw = int(df_raw["contract"].nunique(dropna=False))
    city_distinct_raw = int(df_raw["city"].nunique(dropna=False))

    # Parse for out of range check
    tenure_out_of_range = 0
    monthly_charges_not_positive = 0
    billing_total_mismatch = 0
    unparseable_signup_date = 0
    unknown_plan_id = 0

    for _, r in df_raw.iterrows():
        # plan_id check
        pid = r["plan_id"]
        if not is_missing_val(pid) and pid not in known_plans:
            unknown_plan_id += 1

        # tenure check
        t_val = safe_int(r["tenure_months"])
        t_in_range = False
        if t_val is None or t_val < 1 or t_val > 72:
            tenure_out_of_range += 1
        else:
            t_in_range = True

        # monthly charges check
        m_val = safe_float(r["monthly_charges_inr"])
        m_positive = False
        if m_val is None or m_val <= 0:
            monthly_charges_not_positive += 1
        else:
            m_positive = True

        # billing total mismatch check
        if t_in_range and m_positive:
            expected_total = t_val * m_val
            actual_total = safe_float(r["total_billed_inr"])
            if actual_total is None or abs(actual_total - expected_total) > 1e-2:
                billing_total_mismatch += 1

        # unparseable signup date check
        parsed_dt = pd.to_datetime(r["signup_date"], errors="coerce")
        if pd.isna(parsed_dt):
            unparseable_signup_date += 1

    audit_rows = [
        ["rows", rows_count],
        ["exact_duplicate_rows", exact_duplicate_rows],
        ["key_duplicate_rows_after_exact", key_duplicate_rows_after_exact],
        ["missing_tenure_months", missing_tenure],
        ["missing_monthly_charges_inr", missing_charges],
        ["missing_support_calls_30d", missing_calls],
        ["missing_plan_id", missing_plan_id],
        ["contract_distinct_raw", contract_distinct_raw],
        ["city_distinct_raw", city_distinct_raw],
        ["tenure_out_of_range", tenure_out_of_range],
        ["monthly_charges_not_positive", monthly_charges_not_positive],
        ["billing_total_mismatch", billing_total_mismatch],
        ["unparseable_signup_date", unparseable_signup_date],
        ["unknown_plan_id", unknown_plan_id]
    ]

    with open("outputs/audit_report.csv", "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["check", "value"])
        w.writerows(audit_rows)

    # ==========================================
    # 3. CLEANING PIPELINE FUNCTIONS
    # ==========================================
    def perform_clean(df_input):
        df = df_input.copy()

        # Step 1: Trim columns & collapse repeated internal spaces
        for col in df.columns:
            df[col] = df[col].astype(str).apply(lambda x: re.sub(r'\s+', ' ', x.strip()))

        # Step 2: Set empty/missing placeholders to empty string, EXCEPT cancellation_reason
        for col in df.columns:
            if col == "cancellation_reason":
                continue
            df[col] = df[col].apply(lambda x: "" if x in missing_indicators else x)

        # Step 3: Format name, phone, contract, city
        df["name"] = df["name"].apply(lambda x: x.title())
        df["city"] = df["city"].apply(lambda x: x.title())

        def clean_phone_number(p):
            digits = re.sub(r'\D', '', p)
            return digits[-10:] if len(digits) >= 10 else digits
        df["phone"] = df["phone"].apply(clean_phone_number)

        def clean_contract_value(c):
            low = c.lower().replace(" ", "-")
            if "mnth-to-month" in low:
                return "month-to-month"
            return low
        df["contract"] = df["contract"].apply(clean_contract_value)

        # Step 4: Drop exact duplicates & keep latest stale update
        # Create file indices to preserve ties
        total_before_dedup = len(df)
        df_no_exact = df.drop_duplicates(keep="first").copy()
        exact_dropped = total_before_dedup - len(df_no_exact)

        df_no_exact["_file_idx"] = range(len(df_no_exact))
        df_no_exact["parsed_updated"] = pd.to_datetime(df_no_exact["last_updated"], errors="coerce")

        df_sub_clean = df_no_exact.sort_values(by=["parsed_updated", "_file_idx"]).drop_duplicates(subset=["subscriber_id"], keep="last").copy()
        stale_dropped = len(df_no_exact) - len(df_sub_clean)

        # Step 5: Reject missing or unknown plan_id rows
        rejected_subs_list = []
        valid_sub_rows = []

        for idx, row in df_sub_clean.iterrows():
            pid = row["plan_id"]
            sid = row["subscriber_id"]
            if pid == "":
                rejected_subs_list.append({"entity": "subscriber", "record_id": sid, "reason": "missing_plan_id"})
            elif pid not in known_plans:
                rejected_subs_list.append({"entity": "subscriber", "record_id": sid, "reason": "unknown_plan_id"})
            else:
                valid_sub_rows.append(row)

        df_subs = pd.DataFrame(valid_sub_rows).copy() if valid_sub_rows else pd.DataFrame(columns=df_sub_clean.columns)
        rejected_subs_count = len(df_sub_clean) - len(df_subs)

        # Step 6 & 7: Numeric Conversion & Imputation
        df_subs["tenure_months_imputed"] = False
        df_subs["monthly_charges_inr_imputed"] = False
        df_subs["support_calls_30d_imputed"] = False

        parsed_tenures = []
        parsed_charges = []
        parsed_calls = []

        for idx, row in df_subs.iterrows():
            t_val = safe_int(row["tenure_months"])
            if t_val is None or t_val < 1 or t_val > 72:
                df_subs.at[idx, "tenure_months_imputed"] = True
                parsed_tenures.append(np.nan)
            else:
                parsed_tenures.append(t_val)

            m_val = safe_float(row["monthly_charges_inr"])
            if m_val is None or m_val <= 0 or m_val > 3000:
                df_subs.at[idx, "monthly_charges_inr_imputed"] = True
                parsed_charges.append(np.nan)
            else:
                parsed_charges.append(m_val)

            c_val = safe_int(row["support_calls_30d"])
            if c_val is None or c_val < 0 or c_val > 20:
                df_subs.at[idx, "support_calls_30d_imputed"] = True
                parsed_calls.append(np.nan)
            else:
                parsed_calls.append(c_val)

        df_subs["tenure_months"] = parsed_tenures
        df_subs["monthly_charges_inr"] = parsed_charges
        df_subs["support_calls_30d"] = parsed_calls

        tenure_med = pd.Series(parsed_tenures).median()
        calls_med = pd.Series(parsed_calls).median()

        plan_medians = df_subs.groupby("plan_id")["monthly_charges_inr"].median().to_dict()
        global_charges_median = df_subs["monthly_charges_inr"].median()

        df_subs["tenure_months"] = df_subs["tenure_months"].fillna(tenure_med).astype(int)
        df_subs["support_calls_30d"] = df_subs["support_calls_30d"].fillna(calls_med).astype(int)

        final_charges = []
        for idx, row in df_subs.iterrows():
            val = row["monthly_charges_inr"]
            if pd.isna(val):
                p_med = plan_medians.get(row["plan_id"], global_charges_median)
                final_charges.append(p_med)
            else:
                final_charges.append(val)
        df_subs["monthly_charges_inr"] = final_charges

        # Step 8: signup_date processing
        parsed_dates = pd.to_datetime(df_subs["signup_date"], errors="coerce")
        df_subs["signup_date_invalid"] = parsed_dates.isna()
        df_subs["signup_date"] = parsed_dates.dt.strftime("%Y-%m-%d").fillna("")

        # Step 9: billing mismatch evaluation
        billing_mismatch = []
        for idx, row in df_subs.iterrows():
            is_imputed = row["tenure_months_imputed"] or row["monthly_charges_inr_imputed"]
            if is_imputed:
                billing_mismatch.append(False)
            else:
                tot = safe_float(row["total_billed_inr"])
                expected = row["tenure_months"] * row["monthly_charges_inr"]
                if tot is None or abs(tot - expected) > 1e-2:
                    billing_mismatch.append(True)
                else:
                    billing_mismatch.append(False)
        df_subs["billing_mismatch"] = billing_mismatch

        # Casting remaining target integers strictly
        df_subs["retention_offer_declined"] = df_subs["retention_offer_declined"].fillna(0).astype(int)
        df_subs["churned"] = df_subs["churned"].fillna(0).astype(int)

        # Final columns project
        sub_cols = [
            "subscriber_id", "name", "phone", "city", "plan_id", "contract",
            "tenure_months", "monthly_charges_inr", "support_calls_30d", "autopay",
            "signup_date", "cancellation_reason", "retention_offer_declined", "churned",
            "tenure_months_imputed", "monthly_charges_inr_imputed", "support_calls_30d_imputed",
            "billing_mismatch", "signup_date_invalid"
        ]
        df_subs = df_subs.sort_values(by="subscriber_id").reset_index(drop=True)[sub_cols]
        return df_subs, exact_dropped, stale_dropped, rejected_subs_list, rejected_subs_count

    # ==========================================
    # 4. RUN CLEANS AND VERIFY REPEATABILITY
    # ==========================================
    def get_sha256(path):
        h = hashlib.sha256()
        with open(path, "rb") as f:
            while chunk := f.read(8192):
                h.update(chunk)
        return h.hexdigest()

    # Run 1
    clean_subs_run1, exact_dropped, stale_dropped, rejected_subs_list, rejected_subs_count = perform_clean(df_raw)
    clean_subs_run1.to_csv("data/clean/subscribers.csv", index=False)
    h1 = get_sha256("data/clean/subscribers.csv")

    # Run 2
    clean_subs_run2, _, _, _, _ = perform_clean(df_raw)
    clean_subs_run2.to_csv("data/clean/subscribers.csv", index=False)
    h2 = get_sha256("data/clean/subscribers.csv")

    if h1 != h2:
        raise ValueError("Warning: SHA256 mismatch detected across multiple runs!")

    # Save reference subscribers ids
    clean_sub_ids = set(clean_subs_run1["subscriber_id"].tolist())

    # ==========================================
    # 5. CLEAN TICKETS & USAGE
    # ==========================================
    rejected_tickets = 0
    rejected_usage_rows = 0

    # Process tickets
    with open("data/ticket_store.json", "r", encoding="utf-8") as f:
        tickets = json.load(f)

    clean_tickets = []
    for t in tickets:
        sid = t["subscriber_id"]
        if sid not in clean_sub_ids:
            rejected_subs_list.append({"entity": "ticket", "record_id": t["ticket_id"], "reason": "orphan_subscriber"})
            rejected_tickets += 1
        else:
            # Parse created_at
            dt = pd.to_datetime(t["created_at"], errors="coerce")
            t["created_at"] = dt.isoformat() if not pd.isna(dt) else t["created_at"]
            t["resolution_hours"] = "" if t["resolution_hours"] is None else t["resolution_hours"]
            clean_tickets.append(t)

    clean_tickets.sort(key=lambda x: x["ticket_id"])
    t_cols = ["ticket_id", "subscriber_id", "created_at", "category", "channel", "priority", "city", "agent_id", "resolution_hours", "text"]
    with open("data/clean/tickets.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=t_cols)
        w.writeheader()
        for t in clean_tickets:
            w.writerow({c: t[c] for c in t_cols})

    # Process usage
    usage_df = pd.read_csv("data/monthly_usage.csv", dtype=str, keep_default_na=False)
    clean_usage = []
    for idx, row in usage_df.iterrows():
        sid = row["subscriber_id"]
        if sid not in clean_sub_ids:
            rejected_subs_list.append({"entity": "monthly_usage", "record_id": f"{sid}|{row['month']}", "reason": "orphan_subscriber"})
            rejected_usage_rows += 1
        else:
            clean_usage.append(row)

    df_usage_clean = pd.DataFrame(clean_usage)
    df_usage_clean.to_csv("data/clean/monthly_usage.csv", index=False)

    # Write rejected rows file
    with open("outputs/rejected_rows.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["entity", "record_id", "reason"])
        for r in rejected_subs_list:
            w.writerow([r["entity"], r["record_id"], r["reason"]])

    # ==========================================
    # 6. RUN VALIDATION REPORTS
    # ==========================================
    violations_raw = []
    violations_clean = []
    raw_with_viol = 0

    for _, r in df_raw.iterrows():
        errs = validate_record(dict(r), SCHEMA)
        if errs:
            raw_with_viol += 1
            for field, rule in errs:
                violations_raw.append((field, rule))

    clean_with_viol = 0
    for _, r in clean_subs_run1.iterrows():
        errs = validate_record(dict(r), SCHEMA)
        if errs:
            clean_with_viol += 1
            for field, rule in errs:
                violations_clean.append((field, rule))

    from collections import Counter
    raw_counts = Counter(violations_raw)
    clean_counts = Counter(violations_clean)

    report_rows = []
    for (field, rule), count in raw_counts.items():
        report_rows.append(["raw", field, rule, count])
    report_rows.append(["raw", "ALL", "rows_with_any_violation", raw_with_viol])

    for (field, rule), count in clean_counts.items():
        report_rows.append(["clean", field, rule, count])
    report_rows.append(["clean", "ALL", "rows_with_any_violation", clean_with_viol])

    report_rows.sort(key=lambda x: (x[1], x[2]))

    with open("outputs/validation_report.csv", "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["stage", "field", "rule", "violations"])
        w.writerows(report_rows)

    # ==========================================
    # 7. WRITE CLEAN LOGS
    # ==========================================
    clean_log = {
        "exact_duplicates_dropped": int(exact_dropped),
        "stale_key_duplicates_dropped": int(stale_dropped),
        "rejected_subscribers": int(rejected_subs_count),
        "imputed_tenure_months": int(clean_subs_run1["tenure_months_imputed"].sum()),
        "imputed_monthly_charges_inr": int(clean_subs_run1["monthly_charges_inr_imputed"].sum()),
        "imputed_support_calls_30d": int(clean_subs_run1["support_calls_30d_imputed"].sum()),
        "billing_mismatch_flagged": int(clean_subs_run1["billing_mismatch"].sum()),
        "signup_date_invalid_flagged": int(clean_subs_run1["signup_date_invalid"].sum()),
        "subscribers_out": len(clean_subs_run1),
        "tickets_out": len(clean_tickets),
        "usage_rows_out": len(df_usage_clean),
        "rejected_tickets": int(rejected_tickets),
        "rejected_usage_rows": int(rejected_usage_rows),
        "sha256_run1": h1,
        "sha256_run2": h2
    }

    with open("outputs/clean_log.json", "w") as f:
        json.dump(clean_log, f, indent=4)

    # ==========================================
    # 8. IMPUTATION EXPERIMENT
    # ==========================================
    targets = []
    for idx, row in clean_subs_run1.iterrows():
        # Filter for subscribers whose raw values were valid and not missing
        raw_sub = df_raw[df_raw["subscriber_id"] == row["subscriber_id"]].iloc[0]
        raw_charge_raw = raw_sub["monthly_charges_inr"].strip()
        if raw_charge_raw not in missing_indicators:
            raw_val = safe_float(raw_charge_raw)
            if raw_val is not None and raw_val > 0:
                targets.append((row["subscriber_id"], row["plan_id"], raw_val))

    n = len(targets)
    rng = random.Random(7)
    indices = rng.sample(range(n), 200)
    hidden_indices = set(indices)

    # Calculate statistics baseline
    observed_charges = [targets[i][2] for i in range(n) if i not in hidden_indices]
    global_mean = sum(observed_charges) / len(observed_charges)
    global_median = float(np.median(observed_charges))

    plan_groups = {}
    for i in range(n):
        if i not in hidden_indices:
            sid, plan_id, charge = targets[i]
            plan_groups.setdefault(plan_id, []).append(charge)

    plan_medians = {pid: float(np.median(vals)) for pid, vals in plan_groups.items()}

    mae_mean = 0.0
    mae_median = 0.0
    mae_plan = 0.0

    for i in indices:
        sid, plan_id, actual = targets[i]
        mae_mean += abs(actual - global_mean)
        mae_median += abs(actual - global_median)

        pred_plan = plan_medians.get(plan_id, global_median)
        mae_plan += abs(actual - pred_plan)

    mae_mean /= 200.0
    mae_median /= 200.0
    mae_plan /= 200.0

    with open("outputs/imputation_experiment.csv", "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["strategy", "mae_inr"])
        w.writerow(["global_mean", round(mae_mean, 2)])
        w.writerow(["global_median", round(mae_median, 2)])
        w.writerow(["plan_median", round(mae_plan, 2)])

if __name__ == "__main__":
    run_clean_pipeline()