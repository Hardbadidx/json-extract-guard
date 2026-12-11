"""Stage 3: validate, then repair only what the validator complains about, and validate again.

Every repair is driven by an error code from schema.check() and is written to a log, so a reviewer
can see what was changed and why. If errors remain after MAX_ROUNDS, the result is marked
needs_review instead of being passed on as if it were fine.
"""
import re

from .coerce import SYMBOLS, coerce, last_amount
from .extract import EMAIL, extract, labelled, lines_of, signoff_name, from_header, CURRENCY_TOKENS
from .parse import AMOUNT_RE, add_days, clean_email, is_ambiguous_numeric_date, parse_amount, parse_date
from .schema import CURRENCIES, check

MAX_ROUNDS = 3
SERVICE_MAIL = re.compile(r"^(?:support|billing|accounts|noreply|no-reply|info|invoices?)@", re.I)


def doc_amounts(text):
    return [parse_amount(m.group(0)) for m in AMOUNT_RE.finditer(text)]


def near(a, b):
    return a is not None and b is not None and abs(a - b) <= 0.011


def relative_due(text, invoice_date):
    t = text.lower()
    if re.search(r"due (?:on|upon) receipt|payable (?:on|upon) receipt|due immediately", t):
        return add_days(invoice_date, 0)
    m = re.search(r"\bnet\s*(\d{1,3})\b|(?:within|in)\s+(\d{1,3})\s+days|(\d{1,3})\s+days", t)
    if m:
        n = int(m.group(1) or m.group(2) or m.group(3))
        return add_days(invoice_date, n)
    return None


def repair_invoice(obj, raw, errors, text, log):
    lines = lines_of(text)
    fields = {e["field"]: e["code"] for e in errors}

    def fix(field, value, why):
        if value is not None and value != obj.get(field):
            log.append({"field": field, "from": obj.get(field), "to": value, "why": why})
            obj[field] = value
            return True
        return False

    changed = False
    code = fields.get("invoice_number")
    if code == "missing":
        v = None
        m = re.search(r"(?:bill|receipt|ref(?:erence)?|document)\s*(?:no\.?|number|#)?\s*[:#.]?\s*([A-Za-z0-9][A-Za-z0-9/-]*\d[A-Za-z0-9/-]*)", text, re.I)
        if m:
            v = m.group(1)
        changed |= fix("invoice_number", v and v.upper(), "invoice number not found under an 'Invoice' label; used a 'Bill/Ref No.' label")
    elif code == "pattern":
        changed |= fix("invoice_number", re.sub(r"[^A-Z0-9/-]", "", obj["invoice_number"].upper()).strip("-/"), "normalised the invoice number (upper case, stray characters removed)")

    if fields.get("invoice_date") in ("missing", "format", "type"):
        v = None
        for ln in lines:
            if re.search(r"due|terms", ln, re.I):
                continue
            v = parse_date(ln)
            if v:
                break
        changed |= fix("invoice_date", v, "no labelled issue date; used the first date in the document")

    inv = obj.get("invoice_date")
    inv_ok = isinstance(inv, str) and re.search(r"^\d{4}-\d{2}-\d{2}$", inv)
    if fields.get("due_date") in ("missing", "format", "type") and inv_ok:
        changed |= fix("due_date", relative_due(text, inv), "due date given as payment terms; computed from the invoice date")
    if fields.get("due_date") == "order":
        a, b = raw.get("invoice_date"), raw.get("due_date")
        if is_ambiguous_numeric_date(a) or is_ambiguous_numeric_date(b):
            a2, b2 = parse_date(a, month_first=True), parse_date(b, month_first=True)
            if a2 and b2 and b2 >= a2:
                changed |= fix("invoice_date", a2, "due date was before the issue date; re-read both dates month-first (US style)")
                changed |= fix("due_date", b2, "due date was before the issue date; re-read both dates month-first (US style)")

    if fields.get("bill_to_email") == "format":
        changed |= fix("bill_to_email", clean_email(obj["bill_to_email"]), "cleaned the e-mail address")
    elif fields.get("bill_to_email") == "missing":
        cands = [m.group(0) for m in re.finditer(EMAIL, text) if not SERVICE_MAIL.search(m.group(0))]
        changed |= fix("bill_to_email", clean_email(cands[0]) if cands else None, "no 'Bill to' e-mail; used the first non-service address")

    if fields.get("currency") in ("missing", "enum", "type"):
        v = None
        for m in re.finditer(CURRENCY_TOKENS, text):
            tok = m.group(0)
            c = tok if re.search(r"^[A-Z]{3}$", tok) else SYMBOLS.get(tok)
            if c in CURRENCIES:
                v = c
                break
        changed |= fix("currency", v, "currency not recognised next to the total; used the first known currency in the document")

    s, t, tot = obj.get("subtotal"), obj.get("tax"), obj.get("total")
    have = [x is not None for x in (s, t, tot)]
    if have.count(False) == 1:
        if tot is None:
            changed |= fix("total", round(s + t, 2), "total missing; derived as subtotal + tax")
        elif t is None:
            if re.search(r"tax[- ]exempt|no tax|zero[- ]rated|0% (?:tax|vat|gst|sst)", text, re.I):
                changed |= fix("tax", 0.0, "document says no tax applies")
            else:
                changed |= fix("tax", round(tot - s, 2), "tax missing; derived as total - subtotal")
        else:
            changed |= fix("subtotal", round(tot - t, 2), "subtotal missing; derived as total - tax")
    elif fields.get("total") == "sum":
        amts = doc_amounts(text)
        if any(near(x, s + t) for x in amts):
            changed |= fix("total", round(s + t, 2), "totals did not add up; subtotal + tax appears in the document, so used it as the total")
        elif any(near(x, tot - s) for x in amts):
            changed |= fix("tax", round(tot - s, 2), "totals did not add up; total - subtotal appears in the document, so used it as the tax")
        elif any(near(x, tot - t) for x in amts):
            changed |= fix("subtotal", round(tot - t, 2), "totals did not add up; total - tax appears in the document, so used it as the subtotal")
    return changed


def name_from_email(addr):
    local = addr.split("@")[0]
    parts = re.split(r"[._]", local)
    if len(parts) >= 2 and all(re.search(r"^[a-z]{2,}$", p) for p in parts):
        return " ".join(p[0].upper() + p[1:] for p in parts)
    return None


def repair_support(obj, raw, errors, text, log):
    lines = lines_of(text)
    fields = {e["field"]: e["code"] for e in errors}

    def fix(field, value, why):
        if value is not None and value != obj.get(field):
            log.append({"field": field, "from": obj.get(field), "to": value, "why": why})
            obj[field] = value
            return True
        return False

    changed = False
    code = fields.get("customer_email")
    if code == "format":
        changed |= fix("customer_email", clean_email(obj["customer_email"]), "cleaned the e-mail address (case, brackets, 'at'/'dot')")
    elif code == "missing":
        cands = [m.group(0) for m in re.finditer(EMAIL, text) if not SERVICE_MAIL.search(m.group(0))]
        v = cands[0] if cands else clean_email(first_obfuscated(text))
        changed |= fix("customer_email", clean_email(v) if v else None, "no sender address in the header; used the first address in the text")

    if fields.get("customer_name") in ("missing", "minLength"):
        v = signoff_name(lines) or from_header(lines)[0]
        why = "no name label; used the sign-off or the 'From:' display name"
        if not v and isinstance(obj.get("customer_email"), str) and "@" in obj["customer_email"]:
            v = name_from_email(obj["customer_email"])
            why = "no name anywhere; guessed it from the e-mail address (first.last)"
        changed |= fix("customer_name", v, why)

    if fields.get("order_id") == "pattern":
        digits = re.sub(r"\D", "", obj["order_id"])
        changed |= fix("order_id", "ORD-" + digits if len(digits) == 6 else None, "normalised the order number to ORD-123456")
    return changed


def first_obfuscated(text):
    m = re.search(r"[A-Za-z0-9._%+-]+\s*[\[(]?\s*\bat\b\s*[\])]?\s*[A-Za-z0-9-]+(?:\s*[\[(]?\s*\bdot\b\s*[\])]?\s*[A-Za-z]{2,})+", text, re.I)
    return m.group(0) if m else None


def run(text, kind=None):
    """Full pipeline: extract -> coerce -> (validate -> repair) x MAX_ROUNDS -> result with an audit log."""
    from .extract import detect_kind
    kind = kind or detect_kind(text)
    raw = extract(text, kind)
    obj = coerce(raw, kind)
    first_pass = dict(obj)
    first_errors = check(first_pass, kind)
    log = []
    errors = first_errors
    rounds = 0
    while errors and rounds < MAX_ROUNDS:
        rounds += 1
        fn = repair_invoice if kind == "invoice" else repair_support
        if not fn(obj, raw, errors, text, log):
            break
        errors = check(obj, kind)
    return {
        "kind": kind,
        "data": obj,
        "status": "valid" if not errors else "needs_review",
        "errors": errors,
        "repairs": log,
        "rounds": rounds,
        "first_pass": {"data": first_pass, "valid": not first_errors, "errors": first_errors},
        "raw": raw,
    }
