"""
Turns Indian bank and UPI messages into structured transactions with plain rules.

Rules, not an LLM: amounts must be exact, results must be repeatable, and raw messages
never leave the server. Every field carries its position so the UI can highlight it.
"""

import re
from dataclasses import dataclass, field
from datetime import date, datetime, timedelta

from app.clock import today

MAX_MESSAGES = 200
MAX_SMS_CHARS = 1000  # real alerts are under 500; the cap also keeps the patterns below fast
MAX_PAISE = 10**11  # ₹100 crore: anything larger is a misread

_AMOUNT = re.compile(r"(?:\bINR|\bRs\.?|₹)\s*(\d[\d,]*(?:\.\d{1,2})?)", re.I)
_BALANCE_BEFORE = re.compile(r"(?:bal|balance|limit|lmt|outstanding|min(?:imum)? due)\b[^.;\n]{0,22}$", re.I)

_DEBIT = re.compile(r"\b(debited|spent|paid|withdrawn|sent|purchase|deducted|txn of|transaction of)\b", re.I)
_CREDIT = re.compile(r"\b(credited|received|deposited|refund(?:ed)?|reversed)\b", re.I)

_NOT_A_TXN = [
    (re.compile(r"\b(otp|one[- ]time password|verification code)\b", re.I), "This is an OTP message. Never share OTPs."),
    (re.compile(r"\b(declined|failed|unsuccessful|could not be processed)\b", re.I), "The payment did not go through."),
    (re.compile(r"\b(will be (?:auto[- ]?)?(?:debited|deducted)|has requested|requested money|is due|due on|due date)\b", re.I),
     "This is a reminder, not a completed payment."),
]

_END = (r"(?=\s+(?:on|via|from|using|through|dated|towards|thru|for)\b|\s*(?:UPI|Ref|Refno|RRN|Txn|Avl|Avbl|Available|Bal|Not you|If not|Call|Info)\b"
        r"|\s*[;,(\n]|\.\s|\.$|\s-\s?|$)")
_NAME = r"([A-Za-z0-9+][\w &'@.*/+-]{1,48}?)"
_DEBIT_MERCHANT = [
    re.compile(r"\((?!UPI)([A-Za-z][\w &'.-]{2,40})\)\s+(?:via|on|using)", re.I),
    re.compile(rf";\s*{_NAME}\s+credited\b", re.I),
    re.compile(rf"\bInfo:?\s*{_NAME}{_END}", re.I),
    re.compile(rf"\b(?:trf to|transferred to|paid to|sent to)\s+{_NAME}{_END}", re.I),
    re.compile(rf"\b(?:at|towards)\s+(?!\d{{1,2}}:){_NAME}{_END}", re.I),
    re.compile(rf"\bto\s+(?!(?:a/?c|your|block|\d{{5,}}(?![\d@])))(?:VPA\s+)?{_NAME}{_END}", re.I),
    re.compile(rf"\bfor\s+(?!(?:rs|inr|₹|upi)){_NAME}{_END}", re.I),
]
_CREDIT_MERCHANT = [
    re.compile(rf"\b(?:from|by)\s+(?!(?:rs|inr|a/?c|your)\b)(?:VPA\s+)?{_NAME}{_END}", re.I),
    re.compile(rf"\bInfo:?\s*{_NAME}{_END}", re.I),
    re.compile(rf"\btowards\s+{_NAME}{_END}", re.I),
]
_ATM = re.compile(r"\b(atm|cash withdrawal|withdrawn)\b", re.I)
_ACCOUNT = re.compile(r"(?:a/?c(?:ct)?|account|card|acct)\s*(?:no\.?|ending(?: with| in)?)?\s*[:\-]?\s*[xX*•]*\s?(\d{3,4})(?!\d)", re.I)

_MONTHS = "jan feb mar apr may jun jul aug sep oct nov dec".split()
_DATES = [
    ("ymd", re.compile(r"(?<!\d)(20\d{2})-(\d{2})-(\d{2})(?!\d)")),
    ("dmony", re.compile(rf"(?<!\d)(\d{{1,2}})[-/ ]?({'|'.join(_MONTHS)})[a-z]*[-/, ]*(\d{{4}}|\d{{2}})(?!\d)", re.I)),
    ("dmy", re.compile(r"(?<!\d)(\d{1,2})[-/.](\d{1,2})[-/.](\d{4}|\d{2})(?!\d)")),
]
_BANKS = ["HDFC", "SBI", "ICICI", "Axis", "Kotak", "PNB", "Canara", "Union Bank", "IDFC", "Yes Bank", "IndusInd",
          "Bank of Baroda", "Federal", "Paytm", "PhonePe", "Google Pay", "GPay"]


@dataclass
class ParsedSms:
    raw: str
    ok: bool = False
    reason: str | None = None
    amount_paise: int = 0
    direction: str = "debit"
    merchant: str = ""
    txn_date: date | None = None
    date_found: bool = False
    bank: str | None = None
    account_last4: str | None = None
    is_cash: bool = False
    spans: list[dict] = field(default_factory=list)


def split_messages(text: str) -> list[str]:
    """Blank lines separate messages. A block of one-line messages is also split."""
    blocks: list[list[str]] = [[]]
    for line in text.splitlines():
        line = re.sub(r"\s+", " ", line).strip()
        if line:
            blocks[-1].append(line)
        elif blocks[-1]:
            blocks.append([])

    messages: list[str] = []
    for lines in filter(None, blocks):
        complete = 0
        for line in lines:
            head = line[:MAX_SMS_CHARS]
            complete += bool(_AMOUNT.search(head) and (_DEBIT.search(head) or _CREDIT.search(head)))
        # "Sent Rs.250" on its own line is the start of one multi-line message, so ask for two.
        messages.extend(lines if complete >= 2 else ["\n".join(lines)])
    return messages


def _find_date(text: str) -> tuple[date, int, int] | None:
    for kind, pattern in _DATES:
        for m in pattern.finditer(text):
            a, b, c = m.groups()
            try:
                if kind == "ymd":
                    found = date(int(a), int(b), int(c))
                else:
                    month = _MONTHS.index(b[:3].lower()) + 1 if kind == "dmony" else int(b)
                    year = int(c) + (2000 if len(c) == 2 else 0)
                    found = date(year, month, int(a))
            except ValueError:
                continue
            if datetime(2000, 1, 1).date() <= found <= today() + timedelta(days=1):
                return found, m.start(), m.end()
    return None


def _tidy(name: str) -> str:
    name = re.sub(r"\s+", " ", name).strip(" .-*/&'")
    phone = re.fullmatch(r"\+?[\d\s-]*?(\d{4})(?:@\w+)?", name)
    if phone:  # a bare phone number or phone@bank: keep only the last digits
        return f"UPI payment {phone.group(1)}"
    return name[:48]


def parse_sms(raw: str) -> ParsedSms:
    text = re.sub(r"[ \t]+", " ", raw).strip()
    result = ParsedSms(raw=text)
    if len(text) > MAX_SMS_CHARS:
        result.reason = "This is too long to be a bank message."
        return result

    for pattern, reason in _NOT_A_TXN:
        if pattern.search(text):
            result.reason = reason
            return result

    amount = next((m for m in _AMOUNT.finditer(text) if not _BALANCE_BEFORE.search(text[: m.start()])), None)
    if amount is None:
        result.reason = "No amount found."
        return result
    result.amount_paise = round(float(amount.group(1).replace(",", "")) * 100)
    if not 0 < result.amount_paise <= MAX_PAISE:
        result.reason = "The amount does not look right."
        return result

    debit, credit = _DEBIT.search(text), _CREDIT.search(text)
    if not debit and not credit:
        result.reason = "Could not tell if money was spent or received."
        return result
    result.direction = "debit" if debit and (not credit or debit.start() < credit.start()) else "credit"
    result.spans.append({"field": "amount", "start": amount.start(), "end": amount.end()})

    if result.direction == "debit" and _ATM.search(text):
        result.is_cash, result.merchant = True, "ATM withdrawal"
    else:
        for pattern in _DEBIT_MERCHANT if result.direction == "debit" else _CREDIT_MERCHANT:
            m = pattern.search(text)
            if m and _tidy(m.group(1)):
                result.merchant = _tidy(m.group(1))
                result.spans.append({"field": "merchant", "start": m.start(1), "end": m.end(1)})
                break
        else:
            result.merchant = "Unknown payee" if result.direction == "debit" else "Unknown sender"

    found = _find_date(text)
    if found:
        result.txn_date, start, end = found
        result.date_found = True
        result.spans.append({"field": "date", "start": start, "end": end})
    else:
        result.txn_date = today()

    account = _ACCOUNT.search(text)
    if account:
        result.account_last4 = account.group(1)
        result.spans.append({"field": "account", "start": account.start(), "end": account.end()})
    result.bank = next((b for b in _BANKS if re.search(rf"\b{b}\b", text, re.I)), None)
    result.spans.sort(key=lambda s: s["start"])
    result.ok = True
    return result
