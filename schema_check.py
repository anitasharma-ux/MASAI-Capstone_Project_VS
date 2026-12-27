import csv
import os

SCHEMA = {
    "subscriber_id": {"type": "str", "required": True},
    "plan_id": {"type": "str", "required": True, "allowed": ["P01", "P02", "P03", "P04", "P05", "P06", "P07", "P08"]},
    "contract": {"type": "str", "required": True, "allowed": ["Month-to-month", "One year", "Two year"]},
    "tenure_months": {"type": "int", "required": True, "min": 1, "max": 72},
    "monthly_charges_inr": {"type": "float", "required": True, "min": 1, "max": 5000},
    "support_calls_30d": {"type": "int", "required": True, "min": 0, "max": 20},
    "autopay": {"type": "str", "required": True, "allowed": ["Yes", "No"]},
}

MISSING_TOKENS = {"", "NA", "null", "None"}


def is_missing(val):
    if val is None:
        return True
    return str(val).strip() in MISSING_TOKENS


def safe_int(val):
    try:
        # Handle string numbers cleanly without allowing floats like "12.5" as int
        s = str(val).strip()
        f = float(s)
        if f.is_integer() and "." not in s:
            return int(s)
        return None
    except (ValueError, TypeError):
        return None


def safe_float(val):
    try:
        return float(str(val).strip())
    except (ValueError, TypeError):
        return None


def validate_record(record, schema):
    """Return a list of (field, rule) pairs for every rule a record fails."""
    errors = []

    for field, rules in schema.items():
        raw_val = record.get(field)

        # 1. Check 'required' rule (empty, NA, null, None)
        if is_missing(raw_val):
            if rules.get("required"):
                errors.append((field, "required"))
            continue  # Stop further checks on this field

        # 2. Check 'type' rule using safe conversion helpers
        expected_type = rules.get("type")
        val = raw_val

        if expected_type == "int":
            val = safe_int(raw_val)
            if val is None:
                errors.append((field, "type"))
                continue
        elif expected_type == "float":
            val = safe_float(raw_val)
            if val is None:
                errors.append((field, "type"))
                continue
        elif expected_type == "str":
            if not isinstance(raw_val, str):
                errors.append((field, "type"))
                continue

        # 3. Check 'min', 'max', and 'allowed' in that exact order (without normalizing)
        if "min" in rules and val < rules["min"]:
            errors.append((field, "min"))

        if "max" in rules and val > rules["max"]:
            errors.append((field, "max"))

        if "allowed" in rules and val not in rules["allowed"]:
            errors.append((field, "allowed"))

    return errors


def evaluate_file(filepath, stage, schema):
    """Run validate_record on every row of a CSV and return report rows."""
    if not os.path.exists(filepath):
        return []

    with open(filepath, "r", encoding="utf-8") as f:
        rows = list(csv.DictReader(f))

    pair_counts = {}
    rows_with_any_violation = 0

    for row in rows:
        violations = validate_record(row, schema)
        if len(violations) > 0:
            rows_with_any_violation += 1
        for field, rule in violations:
            pair_counts[(field, rule)] = pair_counts.get((field, rule), 0) + 1

    report_rows = []
    for (field, rule), count in sorted(pair_counts.items()):
        report_rows.append([stage, field, rule, count])

    report_rows.append([stage, "ALL", "rows_with_any_violation", rows_with_any_violation])
    return report_rows


def write_validation_report():
    os.makedirs("outputs", exist_ok=True)
    report = []
    report.extend(evaluate_file("data/raw_subscribers.csv", "raw", SCHEMA))
    report.extend(evaluate_file("data/clean_subscribers.csv", "clean", SCHEMA))

    with open("outputs/validation_report.csv", "w", newline="", encoding="utf-8") as f:
        writer = csv.writer(f)
        writer.writerow(["stage", "field", "rule", "violations"])
        writer.writerows(report)

    print("Saved outputs/validation_report.csv!")


if __name__ == "__main__":
    write_validation_report()