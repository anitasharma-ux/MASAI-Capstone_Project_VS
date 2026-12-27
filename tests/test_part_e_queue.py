from datetime import date, timedelta

import pandas as pd

from part_e_queue import build_queues


def test_queues_use_required_sort_keys_and_distinct_subscriber_metrics():
    extraction_results = pd.DataFrame([
        {"ticket_id": "T1", "status": "accepted", "urgency": "urgent", "issue_type": "billing"},
        {"ticket_id": "T2", "status": "accepted", "urgency": "urgent", "issue_type": "technical"},
        {"ticket_id": "T3", "status": "accepted", "urgency": "normal", "issue_type": "other"},
        {"ticket_id": "T4", "status": "accepted", "urgency": "low", "issue_type": "billing"},
        {"ticket_id": "T5", "status": "rejected", "urgency": "", "issue_type": ""},
    ])
    tickets = pd.DataFrame([
        {"ticket_id": "T1", "subscriber_id": "S1", "created_at": "2026-01-01"},
        {"ticket_id": "T2", "subscriber_id": "S2", "created_at": "2026-01-02"},
        {"ticket_id": "T3", "subscriber_id": "S2", "created_at": "2026-01-03"},
        {"ticket_id": "T4", "subscriber_id": "S4", "created_at": "2026-01-04"},
    ])
    churn_scores = pd.DataFrame([
        {"subscriber_id": "S1", "risk_band": "Low", "churn_probability": 0.99},
        {"subscriber_id": "S2", "risk_band": "High", "churn_probability": 0.20},
        {"subscriber_id": "S4", "risk_band": "Low", "churn_probability": 0.10},
    ])
    features = pd.DataFrame([
        {"subscriber_id": "S1", "churned": 0},
        {"subscriber_id": "S2", "churned": 1},
        {"subscriber_id": "S4", "churned": 0},
    ])

    priority_queue, evaluation = build_queues(
        extraction_results, tickets, churn_scores, features
    )

    assert priority_queue["ticket_id"].tolist() == ["T2", "T1", "T3", "T4"]
    assert list(priority_queue.columns) == [
        "ticket_id", "subscriber_id", "urgency", "issue_type", "risk_band", "churn_probability"
    ]
    assert evaluation == {
        "base_churn_rate": 1 / 3,
        "urgency_only_distinct_subscribers": 3,
        "urgency_only_churn_rate": 1 / 3,
        "risk_aware_distinct_subscribers": 3,
        "risk_aware_churn_rate": 1 / 3,
        "risk_aware_lift": 1.0,
        "urgency_only_low_band_tickets": 2,
    }


def test_risk_aware_queue_is_capped_at_25_and_urgency_is_primary():
    count = 26
    ids = [f"T{i:02}" for i in range(count)]
    subscriber_ids = [f"S{i:02}" for i in range(count)]
    extraction_results = pd.DataFrame([
        {"ticket_id": ticket_id, "status": "accepted", "urgency": "urgent", "issue_type": "billing"}
        for ticket_id in ids
    ])
    tickets = pd.DataFrame([
        {
            "ticket_id": ticket_id,
            "subscriber_id": subscriber_id,
            "created_at": (date(2026, 1, 1) + timedelta(days=i)).isoformat(),
        }
        for i, (ticket_id, subscriber_id) in enumerate(zip(ids, subscriber_ids))
    ])
    churn_scores = pd.DataFrame([
        {"subscriber_id": subscriber_id, "risk_band": "Low", "churn_probability": 0.1}
        for subscriber_id in subscriber_ids
    ])
    features = pd.DataFrame([
        {"subscriber_id": subscriber_id, "churned": int(i == 0)}
        for i, subscriber_id in enumerate(subscriber_ids)
    ])

    priority_queue, _ = build_queues(
        extraction_results, tickets, churn_scores, features
    )

    assert len(priority_queue) == 25
    assert priority_queue["ticket_id"].tolist() == ids[:25]
