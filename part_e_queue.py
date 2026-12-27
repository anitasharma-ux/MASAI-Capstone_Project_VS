import json
import os

import pandas as pd


EXPECTED_ACCEPTED_EXTRACTIONS = 293
QUEUE_SIZE = 25
URGENCY_ORDER = {"urgent": 0, "normal": 1, "low": 2}
RISK_BAND_ORDER = {"High": 0, "Medium": 1, "Low": 2}
PRIORITY_QUEUE_COLUMNS = [
    "ticket_id",
    "subscriber_id",
    "urgency",
    "issue_type",
    "risk_band",
    "churn_probability",
]


def build_queues(extraction_results, tickets, churn_scores, features, queue_size=QUEUE_SIZE):
    required_columns = (
        (extraction_results, {"ticket_id", "status", "urgency", "issue_type"}, "extraction results"),
        (tickets, {"ticket_id", "subscriber_id", "created_at"}, "clean tickets"),
        (churn_scores, {"subscriber_id", "risk_band", "churn_probability"}, "churn scores"),
        (features, {"subscriber_id", "churned"}, "subscriber features"),
    )
    for frame, required, name in required_columns:
        missing = required - set(frame.columns)
        if missing:
            raise ValueError(f"{name} missing required columns: {sorted(missing)}")

    accepted = extraction_results.loc[extraction_results["status"] == "accepted"].copy()
    if accepted.empty:
        raise ValueError("No accepted extractions are available to queue.")
    if accepted["ticket_id"].duplicated().any():
        raise ValueError("Accepted extraction ticket IDs must be unique.")
    if tickets["ticket_id"].duplicated().any():
        raise ValueError("Ticket IDs in clean ticket data must be unique.")
    if churn_scores["subscriber_id"].duplicated().any():
        raise ValueError("Subscriber IDs in churn scores must be unique.")
    if features["subscriber_id"].duplicated().any():
        raise ValueError("Subscriber IDs in the feature table must be unique.")

    accepted = accepted[["ticket_id", "urgency", "issue_type"]]
    accepted["urgency"] = accepted["urgency"].astype(str).str.lower()
    invalid_urgencies = sorted(set(accepted["urgency"]) - set(URGENCY_ORDER))
    if invalid_urgencies:
        raise ValueError(f"Unknown urgency values: {invalid_urgencies}")
    if accepted[["ticket_id", "issue_type"]].isna().any().any():
        raise ValueError("Accepted extractions must include ticket_id and issue_type.")

    queue_data = accepted.merge(
        tickets[["ticket_id", "subscriber_id", "created_at"]],
        on="ticket_id",
        how="left",
        validate="one_to_one",
        indicator=True,
    )
    missing_tickets = queue_data.loc[queue_data["_merge"] != "both", "ticket_id"].tolist()
    if missing_tickets:
        raise ValueError(f"Accepted tickets missing from clean ticket data: {missing_tickets[:5]}")
    queue_data = queue_data.drop(columns="_merge")

    queue_data = queue_data.merge(
        churn_scores[["subscriber_id", "risk_band", "churn_probability"]],
        on="subscriber_id",
        how="left",
        validate="many_to_one",
        indicator=True,
    )
    missing_scores = queue_data.loc[queue_data["_merge"] != "both", "subscriber_id"].unique().tolist()
    if missing_scores:
        raise ValueError(f"Missing churn scores for subscribers: {missing_scores[:5]}")
    queue_data = queue_data.drop(columns="_merge")

    churned = pd.to_numeric(features["churned"], errors="coerce")
    if churned.isna().any() or not churned.isin([0, 1]).all():
        raise ValueError("Feature-table churned values must be 0 or 1.")
    feature_labels = features[["subscriber_id"]].copy()
    feature_labels["churned"] = churned
    queue_data = queue_data.merge(
        feature_labels,
        on="subscriber_id",
        how="left",
        validate="many_to_one",
        indicator=True,
    )
    missing_features = queue_data.loc[queue_data["_merge"] != "both", "subscriber_id"].unique().tolist()
    if missing_features:
        raise ValueError(f"Missing churn labels for subscribers: {missing_features[:5]}")
    queue_data = queue_data.drop(columns="_merge")

    queue_data["churn_probability"] = pd.to_numeric(
        queue_data["churn_probability"], errors="coerce"
    )
    if not queue_data["churn_probability"].between(0, 1).all():
        raise ValueError("Churn probabilities must be numeric values between 0 and 1.")

    if queue_data["risk_band"].isna().any():
        raise ValueError("Churn scores must include a risk band for each accepted ticket.")
    invalid_bands = sorted(set(queue_data["risk_band"]) - set(RISK_BAND_ORDER))
    if invalid_bands:
        raise ValueError(f"Unknown risk bands: {invalid_bands}")
    queue_data["created_at_sort"] = pd.to_datetime(queue_data["created_at"], errors="coerce")
    if queue_data["created_at_sort"].isna().any():
        raise ValueError("Accepted tickets must have valid created_at timestamps.")
    queue_data["urgency_order"] = queue_data["urgency"].map(URGENCY_ORDER)
    queue_data["risk_band_order"] = queue_data["risk_band"].map(RISK_BAND_ORDER)

    urgency_queue = queue_data.sort_values(
        ["urgency_order", "created_at_sort", "ticket_id"], kind="mergesort"
    ).head(queue_size)
    risk_aware_queue = queue_data.sort_values(
        ["urgency_order", "risk_band_order", "created_at_sort", "ticket_id"],
        kind="mergesort",
    ).head(queue_size)

    def distinct_subscriber_churn_rate(queue):
        labels = queue[["subscriber_id", "churned"]].drop_duplicates("subscriber_id")
        return int(len(labels)), float(labels["churned"].mean())

    base_churn_rate = float(churned.mean())
    if base_churn_rate == 0:
        raise ValueError("Base churn rate is zero; risk-aware lift is undefined.")
    urgency_subscribers, urgency_churn_rate = distinct_subscriber_churn_rate(urgency_queue)
    risk_subscribers, risk_churn_rate = distinct_subscriber_churn_rate(risk_aware_queue)

    evaluation = {
        "base_churn_rate": base_churn_rate,
        "urgency_only_distinct_subscribers": urgency_subscribers,
        "urgency_only_churn_rate": urgency_churn_rate,
        "risk_aware_distinct_subscribers": risk_subscribers,
        "risk_aware_churn_rate": risk_churn_rate,
        "risk_aware_lift": risk_churn_rate / base_churn_rate,
        "urgency_only_low_band_tickets": int((urgency_queue["risk_band"] == "Low").sum()),
    }

    return (
        risk_aware_queue[PRIORITY_QUEUE_COLUMNS].reset_index(drop=True),
        evaluation,
    )


def main():
    extraction_results = pd.read_csv("outputs/extraction_results.csv")
    accepted_count = int((extraction_results["status"] == "accepted").sum())
    if accepted_count != EXPECTED_ACCEPTED_EXTRACTIONS:
        raise ValueError(
            f"Expected {EXPECTED_ACCEPTED_EXTRACTIONS} accepted extractions; found {accepted_count}."
        )

    tickets = pd.read_csv("data/clean/tickets.csv")
    churn_scores = pd.read_csv("outputs/churn_scores.csv")
    features = pd.read_csv("outputs/subscriber_features.csv")
    priority_queue, evaluation = build_queues(
        extraction_results, tickets, churn_scores, features
    )

    os.makedirs("outputs", exist_ok=True)
    priority_queue.to_csv("outputs/priority_queue.csv", index=False)
    with open("outputs/queue_evaluation.json", "w", encoding="utf-8") as f:
        json.dump(evaluation, f, indent=2)
    print(f"Saved {len(priority_queue)} risk-aware tickets to outputs/priority_queue.csv")
    print("Saved queue evaluation to outputs/queue_evaluation.json")


if __name__ == "__main__":
    main()
