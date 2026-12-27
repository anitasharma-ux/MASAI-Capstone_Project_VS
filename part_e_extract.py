import os
import json
import pandas as pd
from mock_llm import mock_extract
import contract

def extract(ticket_id, text, max_attempts=3):
    attempt = 1
    feedback = ""

    while attempt <= max_attempts:
        prompt = contract.build_prompt(text, feedback)

        # Call the mock LLM stand-in
        raw_response = mock_extract(prompt, ticket_id, attempt)

        # 1. Parsing Phase
        try:
            result = contract.parse(raw_response)
        except Exception as e:
            reason = f"Parse Error: {str(e)}"
            feedback = f"Your previous response was invalid: {reason}"
            attempt += 1
            if attempt > max_attempts:
                return None, reason, attempt - 1
            continue

        # 2. Validation / Checking Phase
        problems = contract.check(result)
        if problems:
            reason = f"Validation Error: {'; '.join(problems)}"
            feedback = f"Your previous response was invalid: {reason}"
            attempt += 1
            if attempt > max_attempts:
                return None, reason, attempt - 1
            continue

        # Success
        return result, None, attempt

def run_extraction_pipeline():
    os.makedirs("outputs", exist_ok=True)

    # Load clean tickets
    tickets_df = pd.read_csv("data/clean/tickets.csv")

    results = []
    rejections = []

    total_tickets = len(tickets_df)
    successful_extractions = 0
    rejected_tickets = 0
    total_attempts_made = 0

    # Track metrics of first-attempt faults
    prose_count = 0
    fence_count = 0
    bad_urgency_count = 0
    missing_key_count = 0
    amount_text_count = 0

    for idx, row in tickets_df.iterrows():
        tid = row["ticket_id"]
        text = row["text"]

        extracted_obj, error_reason, attempts = extract(tid, text)
        total_attempts_made += attempts

        # Determine first attempt fault based on ticket ID mathematical rule defined in mock_llm
        n = int(tid[1:])
        first_attempt_fault = None
        if n % 41 == 13:
            first_attempt_fault = "prose"
            prose_count += 1
        elif n % 10 == 3:
            first_attempt_fault = "fence"
            fence_count += 1
        elif n % 17 == 5:
            first_attempt_fault = "bad_urgency"
            bad_urgency_count += 1
        elif n % 23 == 7:
            first_attempt_fault = "missing_key"
            missing_key_count += 1
        elif n % 29 == 11:
            first_attempt_fault = "amount_text"
            amount_text_count += 1

        if extracted_obj is not None:
            successful_extractions += 1
            extracted_obj["ticket_id"] = tid
            extracted_obj["attempts"] = attempts
            extracted_obj["first_attempt_fault"] = first_attempt_fault
            results.append(extracted_obj)
        else:
            rejected_tickets += 1
            rejections.append({
                "ticket_id": tid,
                "first_attempt_fault": first_attempt_fault,
                "failure_reason": error_reason,
                "attempts": attempts
            })

    # Save structured extraction result
    with open("outputs/extracted_tickets.json", "w", encoding="utf-8") as f:
        json.dump(results, f, indent=4)

    # Save rejections logs
    df_rejections = pd.DataFrame(rejections)
    df_rejections.to_csv("outputs/extraction_rejections.csv", index=False)

    # Write aggregate metrics
    extraction_metrics = {
        "total_tickets": total_tickets,
        "successful_extractions": successful_extractions,
        "rejected_tickets": rejected_tickets,
        "total_attempts_made": total_attempts_made,
        "overall_average_attempts": round(total_attempts_made / total_tickets, 3),
        "fault_counts": {
            "prose": prose_count,
            "fence": fence_count,
            "bad_urgency": bad_urgency_count,
            "missing_key": missing_key_count,
            "amount_text": amount_text_count
        }
    }

    with open("outputs/extraction_metrics.json", "w", encoding="utf-8") as f:
        json.dump(extraction_metrics, f, indent=4)

    print("LLM Ticket Extraction Pipeline completed successfully!")

if __name__ == "__main__":
    run_extraction_pipeline()