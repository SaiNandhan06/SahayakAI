"""Merchant name cleaning, shared by training and serving so both see identical text."""

import re

_GATEWAYS = r"paytm|razorpay|billdesk|payu|ccavenue|cashfree|phonepe|gpay|bharatpe|upi|pos|vpa|ecom"
_GATEWAY_PREFIX = re.compile(rf"^(?:(?:{_GATEWAYS})\s*[*\-/_]\s*)+", re.I)
_SUFFIX = re.compile(r"\b(pvt|private|ltd|limited|llp|india|ind|in)\b", re.I)


def clean_merchant(raw: str) -> str:
    text = _GATEWAY_PREFIX.sub("", raw.strip())
    text = re.sub(r"@\w+", " ", text)          # UPI handle domain
    text = re.sub(r"[^A-Za-z0-9 ]+", " ", text)
    text = re.sub(r"\b\d{2,}\b", " ", text)    # terminal and order numbers
    stripped = _SUFFIX.sub(" ", text)
    text = stripped if stripped.strip() else text
    return re.sub(r"\s+", " ", text).strip().lower()
