"""Stage 1: rule-based extraction. Finds the raw text of each field (labels first, then sentence patterns).

Returns strings exactly as they appear in the document, or None. Typing happens in coerce.py.
"""
import re

from .parse import money_tokens

MONEY = r"(?:[A-Z]{3}\s?|RM\s?|S\$\s?|\$\s?|€\s?|£\s?|₹\s?|Rs\.?\s?)?\d[\d.,' ]*\d(?:\s?[A-Z]{3}\b)?|(?:[A-Z]{3}\s?|RM\s?|S\$|\$|€|£|₹)\d"
EMAIL = r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}"
SIGNOFF = re.compile(r"^(?:thanks|thank you|regards|kind regards|best regards|best|cheers|sincerely|warm regards|many thanks)[,!.]?$", re.I)
NAME_RE = re.compile(r"^[A-Z][a-zA-Z'-]+(?: [A-Z][a-zA-Z'-]+){1,3}$")


def lines_of(text):
    return [ln.strip() for ln in text.split("\n")]


def labelled(lines, label_re, skip_re=None, money=False):
    """Value after the first line that starts with a label, e.g. 'Invoice Date: 03/04/2026' -> '03/04/2026'.

    With money=True a line only counts if it holds an amount that is not a percentage.
    """
    rx = re.compile(r"^(?:" + label_re + r")\s*[:#.\-]?\s*(.*)$", re.I)
    skip = re.compile(skip_re, re.I) if skip_re else None
    for ln in lines:
        if skip and skip.search(ln):
            continue
        m = rx.search(ln)
        if m and m.group(1).strip() and (not money or money_tokens(m.group(1))):
            return m.group(1).strip()
    return None


def first(pattern, text, flags=0, group=1):
    m = re.search(pattern, text, flags)
    return m.group(group).strip() if m else None


def from_header(lines):
    """('Display Name', 'address') from a 'From:' line, or (None, None)."""
    for ln in lines:
        m = re.search(r"^from:\s*(.*)$", ln, re.I)
        if m:
            v = m.group(1)
            em = re.search(EMAIL, v)
            name = v[:v.find("<")].strip().strip('"') if "<" in v else None
            return (name or None), (em.group(0) if em else None)
    return None, None


# ------------------------------------------------------------------ invoices
def extract_invoice(text):
    lines = lines_of(text)
    raw = {}
    raw["invoice_number"] = (
        first(r"(?:invoice\s*(?:no\.?|number|num\.?|#)|inv\.?\s*(?:no\.?|#))\s*[:#.]?\s*([A-Za-z0-9][A-Za-z0-9/-]*\d[A-Za-z0-9/-]*)", text, re.I)
        or first(r"\b[Ii]nvoice\s+([A-Z]{2,}[-/]?\d[A-Za-z0-9/-]*)", text))
    raw["invoice_date"] = (labelled(lines, r"invoice date|date of issue|issue date|invoice dated|date")
                           or first(r"\bdated\s+([A-Za-z0-9 ,./-]{6,22}?\d{4})", text, re.I))
    raw["due_date"] = (labelled(lines, r"due date|payment due|due by|due on|due")
                       or first(r"\bdue (?:by|on)\s+([A-Za-z0-9 ,./-]{6,22}?\d{4})", text, re.I))
    name, _ = from_header(lines)
    if name:
        raw["vendor_name"] = name
    else:
        raw["vendor_name"] = (labelled(lines, r"vendor|seller|supplier")
                              or next((ln for ln in lines if ln and not re.search(r"^(?:tax\s+)?invoice$|^(?:from|to|subject):", ln, re.I)), None))
    raw["bill_to_email"] = None
    rx = re.compile(r"^(?:bill(?:ed)? to|customer|sold to|to)\b", re.I)
    for i, ln in enumerate(lines):
        if rx.search(ln):
            for nxt in lines[i:i + 4]:
                m = re.search(EMAIL, nxt)
                if m:
                    raw["bill_to_email"] = m.group(0)
                    break
            if raw["bill_to_email"]:
                break
    tax_skip = r"^(?:tax|vat|gst|sst)\s*(?:id|invoice|no\b|reg|number)"
    raw["subtotal"] = (labelled(lines, r"sub[\s-]?total|net amount|net total|amount before tax", money=True)
                       or first(r"sub-?total (?:is|of)\s+(" + MONEY + ")", text, re.I))
    raw["tax"] = (labelled(lines, r"sales tax|service tax|tax|vat|gst|sst", tax_skip, money=True)
                  or first(r"\bplus\s+(?:[A-Za-z ]{2,14}?\s+)?of\s+(" + MONEY + ")", text))
    raw["total"] = (labelled(lines, r"grand total|total due|total amount|amount due|balance due|amount payable|total(?!\s*items)", money=True)
                    or first(r"\btotal (?:due |payable |amount )?(?:is|of)\s+(" + MONEY + ")", text, re.I))
    raw["currency"] = currency_token(raw["total"] or raw["subtotal"] or "") or labelled(lines, r"currency")
    return raw


CURRENCY_TOKENS = r"\b(?:MYR|USD|EUR|GBP|SGD|INR|AUD|JPY|CNY)\b|S\$|US\$|\bRM(?=\s?\d)|\bRs\.?(?=\s?\d)|€|£|₹|\$"


def currency_token(s):
    m = re.search(CURRENCY_TOKENS, s)
    return m.group(0) if m else None


# ------------------------------------------------------------------ support emails
CATEGORY_RULES = [
    ("damaged", r"broken|cracked|damaged|chipped|faulty|defective|stopped working|smashed"),
    ("billing", r"charged|invoice|overcharg|payment|billing|card"),
    ("account", r"log ?in|password|account is locked|sign in|locked out"),
    ("delivery", r"deliver|parcel|tracking|courier|arrived|shipping|package"),
]
ACTION_RULES = [
    ("cancel", r"cancel"),
    ("refund", r"refund|money back"),
    ("replacement", r"replace|new one"),
    ("information", r"tell me|let me know|status|\?"),
]
LOW = r"no rush|whenever|not urgent|no hurry"
HIGH = r"urgent|asap|as soon as possible|immediately|by tomorrow|today"


def classify(text, rules, default):
    t = text.lower()
    for label, rx in rules:
        if re.search(rx, t):
            return label
    return default


def body_of(lines):
    """Lines after the header block (From/To/Subject/Name/Email...) for keyword rules."""
    return "\n".join(ln for ln in lines if not re.search(r"^(?:from|to|subject|name|email|order number):", ln, re.I))


def signoff_name(lines):
    for i, ln in enumerate(lines):
        m = re.search(r"^[-–]\s*([A-Z].+)$", ln)
        if m and NAME_RE.search(m.group(1).strip()):
            return m.group(1).strip()
        if SIGNOFF.search(ln):
            for nxt in lines[i + 1:i + 3]:
                if NAME_RE.search(nxt):
                    return nxt
    return None


def extract_support(text):
    lines = lines_of(text)
    raw = {}
    hname, hmail = from_header(lines)
    raw["customer_name"] = (labelled(lines, r"name")
                            or first(r"[Mm]y name is ([A-Z][a-zA-Z'-]+(?: [A-Z][a-zA-Z'-]+){0,3})", text)
                            or signoff_name(lines) or hname)
    raw["customer_email"] = hmail or labelled(lines, r"e-?mail")
    o = first(r"\b(ORD[-\s]?\d{6})\b", text, re.I) or first(r"order\s*(?:#|number|no\.?|num)\s*[:.]?\s*#?\s*(\d{6})\b", text, re.I)
    raw["order_id"] = o
    body = body_of(lines)
    raw["category"] = classify(body, CATEGORY_RULES, "other")
    raw["requested_action"] = classify(body, ACTION_RULES, "none")
    t = body.lower()
    raw["urgency"] = "low" if re.search(LOW, t) else ("high" if re.search(HIGH, t) else "normal")
    return raw


def detect_kind(text):
    t = text.lower()
    score = sum(1 for w in ("invoice", "subtotal", "total", "tax", "amount due", "bill to") if w in t)
    return "invoice" if score >= 2 else "support_email"


def extract(text, kind):
    return extract_invoice(text) if kind == "invoice" else extract_support(text)
