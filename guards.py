import csv
import os
import re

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

    if re.search(r"(.)\1{7,}", text):
        return "repeated_chars"

    return "allow"


class RateLimiter:
    def __init__(self, max_calls=10, window_seconds=60):
        self.max_calls = max_calls
        self.window_seconds = window_seconds
        self.history = []

    def allow(self, timestamp):
        self.history = [
            call_time
            for call_time in self.history
            if timestamp - self.window_seconds < call_time <= timestamp
        ]
        if len(self.history) < self.max_calls:
            self.history.append(timestamp)
            return True
        return False


def run_evaluations():
    os.makedirs("outputs", exist_ok=True)
    tests_df = pd.read_csv("data/guard_tests.csv")
    guard_results = []
    for _, row in tests_df.iterrows():
        test_id = row["test_id"]
        expected = row["expected"]
        text_val = str(row["text"]) if not pd.isna(row["text"]) else ""
        got = guard(text_val)
        guard_results.append([test_id, expected, got, "true" if got == expected else "false"])

    with open("outputs/guard_results.csv", "w", newline="", encoding="utf-8") as f:
        writer = csv.writer(f)
        writer.writerow(["test_id", "expected", "got", "pass"])
        writer.writerows(guard_results)

    timestamps = [0, 1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 59, 60, 61, 70]
    limiter = RateLimiter(max_calls=10, window_seconds=60)
    with open("outputs/rate_limit_results.csv", "w", newline="", encoding="utf-8") as f:
        writer = csv.writer(f)
        writer.writerow(["index", "timestamp", "allowed"])
        for index, timestamp in enumerate(timestamps):
            writer.writerow([index, timestamp, str(limiter.allow(timestamp)).lower()])


if __name__ == "__main__":
    run_evaluations()
