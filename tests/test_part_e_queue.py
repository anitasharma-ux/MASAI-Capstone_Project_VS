import pandas as pd

from part_e_queue import build_priority_results


def test_priority_results_compare_urgency_and_churn_rankings():
    extractions = pd.DataFrame([
        {"ticket_id": "T1", "urgency": "urgent"},
        {"ticket_id": "T2", "urgency": "normal"},
        {"ticket_id": "T3", "urgency": "low"},
    ])
    tickets = pd.DataFrame([
        {"ticket_id": "T1", "subscriber_id": "S1", "created_at": "2026-01-01"},
        {"ticket_id": "T2", "subscriber_id": "S2", "created_at": "2026-01-02"},
        {"ticket_id": "T3", "subscriber_id": "S3", "created_at": "2026-01-03"},
    ])
    churn_scores = pd.DataFrame([
        {"subscriber_id": "S1", "churn_probability": 0.1, "risk_band": "Low"},
        {"subscriber_id": "S2", "churn_probability": 0.9, "risk_band": "High"},
        {"subscriber_id": "S3", "churn_probability": 0.5, "risk_band": "Medium"},
    ])

    results = build_priority_results(extractions, tickets, churn_scores).set_index("ticket_id")

    assert results["urgency_only_rank"].to_dict() == {"T1": 1, "T2": 2, "T3": 3}
    assert results["churn_risk_rank"].to_dict() == {"T1": 3, "T2": 1, "T3": 2}
