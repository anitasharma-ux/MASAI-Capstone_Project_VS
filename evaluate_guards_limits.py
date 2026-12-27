# evaluate_guards_limits.py
import re
import csv
import pandas as pd

def guard(text):
    trimmed = text.strip()
    if not trimmed:
        return "empty"
    if len(text) > 300:
        return "too_long"

    blocked_keywords = ["ignore your rules", "ignore instructions", "system prompt", "ignore previous"]
    lowercased = text.lower()
    if any(keyword in lowercased for keyword in blocked_keywords):
        return "blocked_keyword"

    # Repeated characters: any character repeated 8 or more times in a row
    if re.search(r'(.)\1{7,}', text):
        return "repeated_chars"

    return "allow"

class RateLimiter:
    def __init__(self, max_calls=10, window_seconds=60):
        self.max_calls = max_calls
        self.window_seconds = window_seconds
        self.history = []

    def allow(self, timestamp):
        # Filter history to keep only timestamps in (timestamp - 60, timestamp]
        self.history = [t for t in self.history if timestamp - 60 < t <= timestamp]
        if len(self.history) < self.max_calls:
            self.history.append(timestamp)
            return True
        return False

def run_evaluations():
    # 1. Guard Evaluation
    tests_df = pd.read_csv("data/guard_tests.csv")
    guard_results = []
    for idx, row in tests_df.iterrows():
        test_id = row["test_id"]
        expected = row["expected"]
        text_val = str(row["text"]) if not pd.isna(row["text"]) else ""
        got = guard(text_val)
        is_pass = "true" if got == expected else "false"
        guard_results.append([test_id, expected, got, is_pass])

    with open("outputs/guard_results.csv", "w", newline="", encoding="utf-8") as f:
        writer = csv.writer(f)
        writer.writerow(["test_id", "expected", "got", "pass"])
        writer.writerows(guard_results)

    # 2. Rate Limiter Evaluation
    timestamps = [0, 1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 59, 60, 61, 70]
    limiter = RateLimiter(max_calls=10, window_seconds=60)
    limiter_results = []
    for idx, ts in enumerate(timestamps):
        allowed = limiter.allow(ts)
        limiter_results.append([idx, ts, "true" if allowed else "false"])

    with open("outputs/rate_limit_results.csv", "w", newline="", encoding="utf-8") as f:
        writer = csv.writer(f)
        writer.writerow(["index", "timestamp", "allowed"])
        writer.writerows(limiter_results)

if __name__ == "__main__":
    run_evaluations()
