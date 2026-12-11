"""Turn the strings found in a document into typed values (numbers, ISO dates, clean emails).

Written in a deliberately simple style so that docs/extractguard.js can mirror it line by line.
"""
import re

MONTHS = {"jan": 1, "feb": 2, "mar": 3, "apr": 4, "may": 5, "jun": 6,
          "jul": 7, "aug": 8, "sep": 9, "oct": 10, "nov": 11, "dec": 12}

AMOUNT_RE = re.compile(r"\d{1,3}(?:[.,' ]\d{3})+(?:[.,]\d{1,2})?|\d+(?:[.,]\d{1,2})?")
EMAIL_RE = re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}")


def parse_amount(s):
    """'RM 1,234.50' -> 1234.5 ; '1.234,50 EUR' -> 1234.5 ; '$80' -> 80.0 ; no number -> None."""
    if s is None:
        return None
    m = AMOUNT_RE.search(str(s))
    if not m:
        return None
    tok = m.group(0).replace("'", "").replace(" ", "")
    last_dot, last_comma = tok.rfind("."), tok.rfind(",")
    if last_dot >= 0 and last_comma >= 0:
        dec = "." if last_dot > last_comma else ","
    elif last_comma >= 0:
        dec = "," if len(tok) - last_comma - 1 <= 2 else None
    elif last_dot >= 0:
        dec = "." if len(tok) - last_dot - 1 <= 2 else None
    else:
        dec = None
    if dec is None:
        digits = tok.replace(",", "").replace(".", "")
        return float(digits)
    whole, frac = tok[:tok.rfind(dec)], tok[tok.rfind(dec) + 1:]
    whole = whole.replace(",", "").replace(".", "")
    return float(whole + "." + frac)


def money_tokens(s):
    """All amounts in a string, skipping percentages: 'SST 6%: RM 29.14' -> ['29.14']."""
    out = []
    t = str(s)
    for m in AMOUNT_RE.finditer(t):
        rest = t[m.end():].lstrip(" ")
        if not rest.startswith("%"):
            out.append(m.group(0))
    return out


def valid_ymd(y, m, d):
    if y < 1900 or y > 2100 or m < 1 or m > 12 or d < 1:
        return False
    days = [31, 29 if (y % 4 == 0 and (y % 100 != 0 or y % 400 == 0)) else 28, 31, 30, 31, 30, 31, 31, 30, 31, 30, 31]
    return d <= days[m - 1]


def iso(y, m, d):
    return "%04d-%02d-%02d" % (y, m, d) if valid_ymd(y, m, d) else None


def year4(y):
    return y + 2000 if y < 100 else y


def parse_date(s, month_first=False):
    """Read a date in the common written forms and return 'YYYY-MM-DD', or None.

    Numeric dates like 03/04/2026 are read day-first (Malaysia, UK, EU) unless month_first=True.
    """
    if s is None:
        return None
    t = str(s).strip()
    m = re.search(r"(\d{4})[-/.](\d{1,2})[-/.](\d{1,2})", t)
    if m:
        return iso(int(m.group(1)), int(m.group(2)), int(m.group(3)))
    m = re.search(r"(\d{1,2})[-/.](\d{1,2})[-/.](\d{2,4})", t)
    if m:
        a, b, y = int(m.group(1)), int(m.group(2)), year4(int(m.group(3)))
        if a > 12:
            return iso(y, b, a)
        if b > 12:
            return iso(y, a, b)
        return iso(y, a, b) if month_first else iso(y, b, a)
    m = re.search(r"(\d{1,2})(?:st|nd|rd|th)?[\s-]+(?:of\s+)?([A-Za-z]{3,9})\.?,?[\s-]+(\d{2,4})", t)
    if m and m.group(2)[:3].lower() in MONTHS:
        return iso(year4(int(m.group(3))), MONTHS[m.group(2)[:3].lower()], int(m.group(1)))
    m = re.search(r"([A-Za-z]{3,9})\.?\s+(\d{1,2})(?:st|nd|rd|th)?,?\s+(\d{4})", t)
    if m and m.group(1)[:3].lower() in MONTHS:
        return iso(int(m.group(3)), MONTHS[m.group(1)[:3].lower()], int(m.group(2)))
    return None


def is_ambiguous_numeric_date(s):
    """True for dates like 03/04/2026 that read differently day-first and month-first."""
    if s is None:
        return False
    m = re.search(r"(?:^|[^\d])(\d{1,2})[-/.](\d{1,2})[-/.](\d{2,4})", str(s))
    return bool(m) and int(m.group(1)) <= 12 and int(m.group(2)) <= 12 and m.group(1) != m.group(2)


def add_days(iso_date, n):
    y, m, d = int(iso_date[0:4]), int(iso_date[5:7]), int(iso_date[8:10])
    for _ in range(n):
        d += 1
        if not valid_ymd(y, m, d):
            d, m = 1, m + 1
            if m > 12:
                m, y = 1, y + 1
    return iso(y, m, d)


def clean_email(s):
    """'mailto:Jane.Tan@Mail.com.' -> 'jane.tan@mail.com' ; 'jane at mail dot com' -> 'jane@mail.com'."""
    if s is None:
        return None
    t = str(s).strip().lower()
    t = re.sub(r"\s*[\[(]?\s*\bat\b\s*[\])]?\s*", "@", t, count=1) if "@" not in t else t
    t = re.sub(r"\s*[\[(]?\s*\bdot\b\s*[\])]?\s*", ".", t)
    m = EMAIL_RE.search(t)
    if not m:
        return None
    return m.group(0).strip(".")
