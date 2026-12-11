"""Stage 2: turn raw strings into typed values with one default reading per field (no second guesses)."""
import re

from .parse import money_tokens, parse_amount, parse_date

SYMBOLS = {"RM": "MYR", "S$": "SGD", "€": "EUR", "£": "GBP", "₹": "INR", "Rs": "INR", "Rs.": "INR",
           "$": "USD", "US$": "USD"}


def last_amount(s):
    """The last number on a line: 'SST 6%:  RM 29.14' -> 29.14."""
    if s is None:
        return None
    found = money_tokens(s)
    return parse_amount(found[-1]) if found else None


def currency_code(tok):
    if tok is None:
        return None
    t = tok.strip()
    if re.search(r"^[A-Z]{3}$", t):
        return t
    return SYMBOLS.get(t, t)


def coerce(raw, kind):
    out = {}
    if kind == "invoice":
        for k in ("invoice_number", "vendor_name", "bill_to_email"):
            out[k] = raw.get(k)
        out["currency"] = currency_code(raw.get("currency"))
        us = out["currency"] == "USD"  # US invoices write numeric dates month-first
        for k in ("invoice_date", "due_date"):
            v = raw.get(k)
            out[k] = parse_date(v, month_first=us) or v
        for k in ("subtotal", "tax", "total"):
            out[k] = last_amount(raw.get(k))
    else:
        for k in ("customer_name", "customer_email", "order_id", "category", "requested_action", "urgency"):
            out[k] = raw.get(k)
    return out
