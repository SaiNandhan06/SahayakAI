import time
from datetime import date

import pytest

from app.sms_parser import parse_sms, split_messages

CASES = [
    ("Your HDFC Bank Account XXXX1234 has been debited with INR 450.00 on 21-Feb-26. Info: SWIGGY. Available Bal: INR 12,340.50.",
     450, "debit", "SWIGGY", date(2026, 2, 21), "1234"),
    ("Your account XXXX5678 has been debited by Rs.1200.00 on date 21Feb26 trf to IRCTC. Avbl Bal Rs.8560.75. -SBI",
     1200, "debit", "IRCTC", date(2026, 2, 21), "5678"),
    ("Rs.500.00 received in your ICICI Bank A/c XXXX9012 from PhonePe on 20-Feb-26 via UPI (Ref No. 612345678901).",
     500, "credit", "PhonePe", date(2026, 2, 20), "9012"),
    ("Rs.350 paid to +91-9876543210 (Raj Kirana Store) via Google Pay on 21 Feb 2026 at 09:15 AM. UPI Ref: 1234567890.",
     350, "debit", "Raj Kirana Store", date(2026, 2, 21), None),
    ("Sent Rs.250.00\nFrom HDFC Bank A/C x1234\nTo Meghana Foods\nOn 05/12/26\nRef 634512345678",
     250, "debit", "Meghana Foods", date(2026, 12, 5), "1234"),
    ("ICICI Bank Acct XX901 debited for Rs 240.00 on 05-Dec-26; SWIGGY credited. UPI:6345.",
     240, "debit", "SWIGGY", date(2026, 12, 5), "901"),
    ("Rs 1,299.00 spent on HDFC Bank Card x4321 at AMAZON PAY INDIA on 2026-12-05:10:22:11. Avl Lmt: Rs 84,000",
     1299, "debit", "AMAZON PAY INDIA", date(2026, 12, 5), "4321"),
    ("Paid Rs.100 to 9876543210@ybl on 05-12-26", 100, "debit", "UPI payment 3210", date(2026, 12, 5), None),
    ("Avl Bal Rs.500. Rs.90 debited to VPA chaayos@okaxis on 1/12/26", 90, "debit", "chaayos@okaxis", date(2026, 12, 1), None),
]


@pytest.mark.parametrize("text,amount,direction,merchant,day,last4", CASES)
def test_reads_bank_formats(text, amount, direction, merchant, day, last4):
    p = parse_sms(text)
    assert (p.ok, p.amount_paise, p.direction, p.merchant, p.txn_date, p.account_last4) == (
        True, amount * 100, direction, merchant, day, last4)


def test_spans_point_at_the_original_text():
    text = CASES[0][0]
    found = {s["field"]: text[s["start"]:s["end"]] for s in parse_sms(text).spans}
    assert found["amount"] == "INR 450.00"
    assert found["merchant"] == "SWIGGY"
    assert found["date"] == "21-Feb-26"


@pytest.mark.parametrize("text", [
    "482913 is your OTP for Rs.500 at AMAZON. Do not share it.",
    "Rs 649 will be debited on 04-Dec-26 for NETFLIX",
    "Your payment of Rs.200 to UBER failed",
    "Your bill of Rs.900 is due on 5 Dec",
    "Hello, how are you?",
    "Rs.0 debited",
    "Rs.99999999999999999 debited at SHOP",
])
def test_skips_messages_that_are_not_payments(text):
    p = parse_sms(text)
    assert not p.ok and p.reason


def test_cash_withdrawal():
    p = parse_sms("Rs.2000.00 withdrawn from ATM on 05-Dec-26 from A/c XX5678. Avl Bal Rs.21,400")
    assert p.is_cash and p.amount_paise == 200_000


def test_impossible_date_falls_back_to_today():
    assert not parse_sms("Rs.10 paid to SHOP on 45/13/26").date_found


def test_splitting():
    one, two = CASES[0][0], CASES[1][0]
    assert split_messages(f"{one}\n\n{two}") == [one, two]
    assert split_messages(f"{one}\n{two}") == [one, two]
    assert len(split_messages(CASES[4][0])) == 1  # one message on several lines stays together


@pytest.mark.parametrize("piece", ["a ", "&'", "(", "at ", "\n", "Rs.", " ", "to a.", "9", "Rs.1 paid to a "])
def test_long_hostile_input_is_fast(piece):
    start = time.perf_counter()
    for size in (900, 50_000):
        for message in split_messages(("Rs.1 paid to " + piece * size)[:size])[:200]:
            parse_sms(message)
    assert time.perf_counter() - start < 1
