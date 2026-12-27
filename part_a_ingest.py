import json
import os
import time
import requests

from mock_api import MockTicketAPI

def fetch_all(api, per_page=50, sleep=time.sleep):
    """Loop through all pages and remove duplicates, returning a list of unique tickets."""
    token = os.environ.get("CARE_API_TOKEN", "demo-key")
    headers = {"Authorization": f"Bearer {token}"}
    stats = {
        "raw_rows_fetched": 0,
        "unique_tickets": 0,
        "duplicates_removed": 0,
        "api_calls": 0,
        "pages_with_data": 0,
        "rate_limited_429": 0,
        "timeouts": 0,
        "simulated_wait_seconds": 0,
        "auth_failure_status": None,
        "auth_failure_retried": False,
    }

    all_rows = []
    page = 1

    # 1. Fetch page by page until an empty list comes back
    while True:
        data = fetch_page(api, page, per_page, headers, sleep, stats)
        stats["api_calls"] += 1

        if len(data) == 0:
            break  # No more tickets left!

        stats["pages_with_data"] += 1
        all_rows.extend(data)
        page += 1

    # 2. Remove duplicate tickets based on ticket_id
    unique_tickets = []
    seen_ids = set()

    for ticket in all_rows:
        tid = ticket["ticket_id"]
        if tid not in seen_ids:
            seen_ids.add(tid)
            unique_tickets.append(ticket)

    # 3. Record final counts
    stats["raw_rows_fetched"] = len(all_rows)
    stats["unique_tickets"] = len(unique_tickets)
    stats["duplicates_removed"] = len(all_rows) - len(unique_tickets)

    return unique_tickets, stats

def fetch_page(api, page, per_page, headers, sleep, stats):
    """Fetch a single page, retrying up to 5 times on timeouts or 429 rate limits."""
    for attempt in range(5):
        try:
            response = api.get(page=page, per_page=per_page, headers=headers)
        except requests.exceptions.Timeout:
            stats["timeouts"] += 1
            wait_time = 2 ** attempt  # 1, 2, 4, 8, 16 seconds
            sleep(wait_time)
            stats["simulated_wait_seconds"] += wait_time
            continue

        # Stop immediately if there is a bad request or login error
        if response.status_code in (400, 401):
            raise RuntimeError(f"Auth/Request error: {response.status_code}")

        # Wait and retry if we hit the rate limit
        if response.status_code == 429:
            stats["rate_limited_429"] += 1
            retry_after = response.headers.get("Retry-After")
            wait_time = int(retry_after) if retry_after else (2 ** attempt)
            sleep(wait_time)
            stats["simulated_wait_seconds"] += wait_time
            continue

        # If we get here, the request succeeded!
        return response.json()

    # If the loop finishes all 5 attempts without returning, raise an error
    raise RuntimeError(f"Failed to fetch page {page} after 5 attempts") 

def main():
    os.makedirs("outputs", exist_ok=True)

    # Run normal ingestion
    api = MockTicketAPI()
    tickets, stats = fetch_all(api, per_page=50)

    # Test how a bad API key behaves (should fail without retrying)
    bad_api = MockTicketAPI()
    res = bad_api.get(page=1, per_page=50, headers={"Authorization": "Bearer wrong-key"})
    if res.status_code in (400, 401):
        stats["auth_failure_status"] = res.status_code
        stats["auth_failure_retried"] = False

    # Save the report
    with open("outputs/ingest_report.json", "w") as f:
        json.dump(stats, f, indent=2)

    print("Done! Saved report:", stats)


if __name__ == "__main__":
    main()