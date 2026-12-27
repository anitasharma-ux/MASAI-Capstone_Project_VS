import os
import csv
import json
import pandas as pd
from mock_llm import mock_extract
import contract

def evaluate_pipeline(tickets_subset, max_attempts):
    accepted_count = 0
    rejected_count = 0
    total_calls = 0
    total_prompt_chars = 0

    results = []

    for idx, row in tickets_subset.iterrows():
        tid = row["ticket_id"]
        text = row["text"]

        attempt = 1
        feedback = ""
        success = False
        last_error = ""
        extracted_obj = None

        while attempt <= max_attempts:
            total_calls += 1
            prompt = contract.build_prompt(text, feedback)
            total_prompt_chars += len(prompt)

            raw_response = mock_extract(prompt, tid, attempt)

            try:
                result = contract.parse(raw_response)
                problems = contract.check(result)
                if problems:
                    last_error = f"Validation Error: {'; '.join(problems)}"
                    feedback = f"Your previous response was invalid: {last_error}"
                    attempt += 1
                else:
                    success = True
                    extracted_obj = result
                    break
            except Exception as e:
                last_error = f"Parse Error: {str(e)}"
                feedback = f"Your previous response was invalid: {last_error}"
                attempt += 1

        if success:
            accepted_count += 1
            results.append({
                "ticket_id": tid,
                "status": "accepted",
                "attempts": attempt,
                "failure_reason": "",
                "issue_type": extracted_obj["issue_type"],
                "urgency": extracted_obj["urgency"]
            })
        else:
            rejected_count += 1
            results.append({
                "ticket_id": tid,
                "status": "rejected",
                "attempts": max_attempts,
                "failure_reason": last_error,
                "issue_type": "",
                "urgency": ""
            })

    mean_attempts = total_calls / len(tickets_subset)
    return accepted_count, rejected_count, mean_attempts, total_prompt_chars, results

def main():
    os.makedirs("outputs", exist_ok=True)

    # Load and subset first 300 tickets in ticket_id order
    df_tickets = pd.read_csv("data/clean/tickets.csv").sort_values("ticket_id").head(300)

    # 1. Evaluate prompt cleaning reduction metrics
    total_before = df_tickets["text"].fillna("").apply(len).sum()
    total_after = df_tickets["text"].apply(contract.clean_for_prompt).apply(len).sum()
    reduction_pct = round(((total_before - total_after) / total_before) * 100.0, 2) if total_before > 0 else 0.0

    prompt_cleaning = {
        "chars_before": int(total_before),
        "chars_after": int(total_after),
        "reduction_pct": reduction_pct
    }
    with open("outputs/prompt_cleaning.json", "w", encoding="utf-8") as f:
        json.dump(prompt_cleaning, f, indent=4)

    # 2. Run extraction evaluations for different max_attempts thresholds
    tradeoff_rows = []
    results_m2 = None

    for m in [1, 2, 3]:
        accepted, rejected, mean_att, p_chars, results = evaluate_pipeline(df_tickets, m)
        tradeoff_rows.append({
            "max_attempts": m,
            "accepted": accepted,
            "rejected": rejected,
            "mean_attempts": round(mean_att, 4),
            "prompt_chars": p_chars
        })
        if m == 2:
            results_m2 = results

    df_tradeoff = pd.DataFrame(tradeoff_rows)
    df_tradeoff.to_csv("outputs/extraction_tradeoff.csv", index=False)

    # Write results file for max_attempts=2
    df_results_m2 = pd.DataFrame(results_m2)
    df_results_m2.to_csv("outputs/extraction_results.csv", index=False)

    # 3. Calculate category agreement rate on accepted tickets for max_attempts=2
    category_mapping = {
        "billing": "billing",
        "router": "technical",
        "roaming": "technical",
        "sim": "technical",
        "cancellation": "cancellation",
        "other": "other"
    }

    accepted_m2_df = df_results_m2[df_results_m2["status"] == "accepted"].copy()
    merged = pd.merge(accepted_m2_df, df_tickets[["ticket_id", "category"]], on="ticket_id")

    matching = 0
    for _, row in merged.iterrows():
        mapped_gold = category_mapping.get(row["category"], "")
        if row["issue_type"] == mapped_gold:
            matching += 1

    agreement_share = round(matching / len(accepted_m2_df), 4) if len(accepted_m2_df) > 0 else 0.0

    quality_metrics = {
        "accepted": int(len(accepted_m2_df)),
        "issue_type_agreement": agreement_share
    }

    with open("outputs/extraction_quality.json", "w", encoding="utf-8") as f:
        json.dump(quality_metrics, f, indent=4)

    print("Part E Tradeoff analysis finished successfully!")

if __name__ == "__main__":
    main()