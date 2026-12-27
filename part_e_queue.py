import json
import os

import pandas as pd


URGENCY_ORDER = {"urgent": 0, "normal": 1, "low": 2}


def build_priority_results(extractions, tickets, churn_scores):
    required_extraction_columns = {"ticket_id", "urgency"}
    required_ticket_columns = {"ticket_id", "subscriber_id", "created_at"}
    required_score_columns = {"subscriber_id", "churn_probability", "risk_band"}

    for frame, required_columns, name in (
        (extractions, required_extraction_columns, "extractions"),
        (tickets, required_ticket_columns, "tickets"),
        (churn_scores, required_score_columns, "churn scores"),
    ):
        missing_columns = required_columns - set(frame.columns)
        if missing_columns:
            raise ValueError(f"{name} missing required columns: {sorted(missing_columns)}")

    if extractions.empty:
        raise ValueError("No successfully extracted tickets are available to queue.")
    if extractions["ticket_id"].duplicated().any():
        raise ValueError("Extracted ticket IDs must be unique.")
    if tickets["ticket_id"].duplicated().any():
        raise ValueError("Ticket IDs in the clean ticket data must be unique.")
    if churn_scores["subscriber_id"].duplicated().any():
        raise ValueError("Subscriber IDs in churn scores must be unique.")

    extractions = extractions[["ticket_id", "urgency"]].copy()
    extractions["urgency"] = extractions["urgency"].astype(str).str.lower()
    invalid_urgencies = sorted(set(extractions["urgency"]) - set(URGENCY_ORDER))
    if invalid_urgencies:
        raise ValueError(f"Unknown urgency values: {invalid_urgencies}")

    ticket_data = extractions.merge(
        tickets[["ticket_id", "subscriber_id", "created_at"]],
        on="ticket_id",
        how="left",
        validate="one_to_one",
        indicator=True,
    )
    missing_tickets = ticket_data.loc[ticket_data["_merge"] != "both", "ticket_id"].tolist()
    if missing_tickets:
        raise ValueError(f"Extracted tickets missing from clean ticket data: {missing_tickets[:5]}")
    ticket_data = ticket_data.drop(columns="_merge")

    queue_data = ticket_data.merge(
        churn_scores[["subscriber_id", "churn_probability", "risk_band"]],
        on="subscriber_id",
        how="left",
        validate="many_to_one",
        indicator=True,
    )
    missing_scores = queue_data.loc[queue_data["_merge"] != "both", "subscriber_id"].unique().tolist()
    if missing_scores:
        raise ValueError(f"Missing churn scores for subscribers: {missing_scores[:5]}")
    queue_data = queue_data.drop(columns="_merge")
    queue_data["churn_probability"] = pd.to_numeric(
        queue_data["churn_probability"], errors="coerce"
    )
    if not queue_data["churn_probability"].between(0, 1).all():
        raise ValueError("Churn probabilities must be numeric values between 0 and 1.")

    queue_data["urgency_order"] = queue_data["urgency"].map(URGENCY_ORDER)
    urgency_ranked = queue_data.sort_values(
        ["urgency_order", "created_at", "ticket_id"], kind="mergesort"
    )
    churn_ranked = queue_data.sort_values(
        ["churn_probability", "urgency_order", "created_at", "ticket_id"],
        ascending=[False, True, True, True],
        kind="mergesort",
    )

    urgency_ranks = dict(zip(urgency_ranked["ticket_id"], range(1, len(urgency_ranked) + 1)))
    churn_ranks = dict(zip(churn_ranked["ticket_id"], range(1, len(churn_ranked) + 1)))

    results = queue_data[
        ["ticket_id", "subscriber_id", "urgency", "churn_probability", "risk_band"]
    ].copy()
    results["urgency_only_rank"] = results["ticket_id"].map(urgency_ranks)
    results["churn_risk_rank"] = results["ticket_id"].map(churn_ranks)
    return results.sort_values("urgency_only_rank").reset_index(drop=True)


def main():
    with open("outputs/extracted_tickets.json", "r", encoding="utf-8") as f:
        extracted_records = json.load(f)
    if not isinstance(extracted_records, list):
        raise ValueError("outputs/extracted_tickets.json must contain a JSON list.")

    tickets = pd.read_csv("data/clean/tickets.csv")
    churn_scores = pd.read_csv("outputs/churn_scores.csv")
    results = build_priority_results(
        pd.DataFrame(extracted_records), tickets, churn_scores
    )

    os.makedirs("outputs", exist_ok=True)
    output_path = "outputs/priority_queue_results.csv"
    results.to_csv(output_path, index=False)
    print(f"Saved {len(results)} ticket rankings to {output_path}")


if __name__ == "__main__":
    main()
