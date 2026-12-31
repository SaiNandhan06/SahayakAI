"""Removes personal identifiers from text before it is stored or sent to the LLM provider."""

import re

_RULES = [
    (re.compile(r"\b[A-Z]{5}\d{4}[A-Z]\b", re.I), "[PAN]"),
    (re.compile(r"\b[\w.+-]+@[\w-]+(?:\.[\w-]+)*\b"), "[email or UPI ID]"),
    (re.compile(r"(?<!\d)(?:\+?91[\s-]?)?[6-9]\d{4}[\s-]?\d{5}(?!\d)"), "[phone]"),
    (re.compile(r"(?<!\d)\d{4}[\s-]\d{4}[\s-]\d{4}(?:[\s-]\d{4})?(?!\d)"), "[ID or card number]"),
    (re.compile(r"(?<!\d)\d{10,19}(?!\d)"), "[number]"),
    (re.compile(r"\b(otp|pin|cvv|password|passcode)\b(\s*(?:is|:|=|-)?\s*)\d{3,8}\b", re.I), r"\1\2[hidden]"),
]


def redact(text: str) -> str:
    for pattern, replacement in _RULES:
        text = pattern.sub(replacement, text)
    return text
