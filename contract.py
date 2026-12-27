# contract.py

import json
import re

# Single Source of Truth Contract
CONTRACT = {
    "reasoning": {"type": str, "required": True},
    "customer_name": {"type": (str, type(None)), "required": True},
    "product": {"type": (str, type(None)), "required": True},
    "issue_type": {"type": str, "required": True, "allowed": ["billing", "technical", "cancellation", "other"]},
    "urgency": {"type": str, "required": True, "allowed": ["urgent", "normal", "low"]},
    "refund_requested": {"type": bool, "required": True},
    "amount_inr": {"type": (int, float, type(None)), "required": True}
}

def clean_for_prompt(text):
    if not text:
        return ""
    return " ".join(text.replace("!", "").split())

def build_prompt(text, feedback=""):
    cleaned_text = clean_for_prompt(text)
    # Serialize the contract structure for the LLM's system rules
    schema_repr = {
        key: {
            "type": "string" if rule["type"] == str else
                    "string or null" if rule["type"] == (str, type(None)) else
                    "boolean" if rule["type"] == bool else
                    "number or null" if rule["type"] == (int, float, type(None)) else str(rule["type"]),
            **({k: v for k, v in rule.items() if k != "type"})
        }
        for key, rule in CONTRACT.items()
    }

    prompt = f"Write only valid JSON following this contract:\n{json.dumps(schema_repr, indent=2)}\n"
    if feedback:
        prompt += f"Feedback on previous attempt:\n{feedback}\n"
    prompt += f"MESSAGE: {cleaned_text}"
    return prompt

def parse(raw):
    stripped = raw.strip()
    # Strict check: wrapper in code fence is a parse failure
    if stripped.startswith("```") or stripped.endswith("```"):
        raise ValueError("JSON must not be wrapped in code fences.")

    obj = json.loads(stripped)
    if not isinstance(obj, dict):
        raise ValueError("Output is not a JSON object.")
    return obj

def check(result):
    problems = []
    for key, rule in CONTRACT.items():
        if key not in result:
            problems.append(f"Missing key: {key}")
            continue

        val = result[key]
        expected_type = rule["type"]

        # Type checking handling tuples of valid types (e.g. str and NoneType)
        if not isinstance(val, expected_type):
            problems.append(f"Key {key} got type {type(val).__name__}, expected {expected_type}")
            continue

        # Amount should not be boolean (since bool is a subclass of int in Python)
        if key == "amount_inr" and isinstance(val, bool):
            problems.append(f"Key {key} got type bool, expected number or null")
            continue

        if "allowed" in rule and val not in rule["allowed"]:
            problems.append(f"Key {key} value '{val}' not in allowed list: {rule['allowed']}")

    return problems