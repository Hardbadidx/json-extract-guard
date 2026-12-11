"""Shared helpers for writing synthetic documents together with their correct ("gold") JSON."""
import datetime as dt

MONTH_NAMES = ["January", "February", "March", "April", "May", "June", "July", "August",
               "September", "October", "November", "December"]


def money(x):
    return round(x + 1e-9, 2)


def fmt_amount(x, style):
    """Write an amount the way a given locale writes it."""
    whole, frac = ("%.2f" % x).split(".")
    groups = []
    while len(whole) > 3:
        groups.insert(0, whole[-3:])
        whole = whole[:-3]
    groups.insert(0, whole)
    if style == "en":          # 1,234.50
        return ",".join(groups) + "." + frac
    if style == "eu":          # 1.234,50
        return ".".join(groups) + "," + frac
    if style == "plain":       # 1234.50
        return "".join(groups) + "." + frac
    if style == "space":       # 1 234,50
        return " ".join(groups) + "," + frac
    if style == "lakh":        # 1,23,450.00 (Indian grouping)
        w = "".join(groups)
        if len(w) <= 3:
            return w + "." + frac
        head, tail = w[:-3], w[-3:]
        parts = []
        while len(head) > 2:
            parts.insert(0, head[-2:])
            head = head[:-2]
        if head:
            parts.insert(0, head)
        return ",".join(parts) + "," + tail + "." + frac
    raise ValueError(style)


def fmt_date(d, style):
    if style == "iso":
        return d.isoformat()
    if style == "dmy_slash":
        return "%02d/%02d/%04d" % (d.day, d.month, d.year)
    if style == "mdy_slash":
        return "%02d/%02d/%04d" % (d.month, d.day, d.year)
    if style == "dmy_dot":
        return "%02d.%02d.%04d" % (d.day, d.month, d.year)
    if style == "d_month_y":
        return "%d %s %d" % (d.day, MONTH_NAMES[d.month - 1], d.year)
    if style == "month_d_y":
        return "%s %d, %d" % (MONTH_NAMES[d.month - 1], d.day, d.year)
    if style == "d_mon_y":
        return "%02d-%s-%d" % (d.day, MONTH_NAMES[d.month - 1][:3], d.year)
    if style == "ordinal":
        suf = "th" if 11 <= d.day <= 13 else {1: "st", 2: "nd", 3: "rd"}.get(d.day % 10, "th")
        return "%d%s %s %d" % (d.day, suf, MONTH_NAMES[d.month - 1], d.year)
    if style == "d_mon_space":
        return "%d %s %d" % (d.day, MONTH_NAMES[d.month - 1][:3], d.year)
    if style == "dmy_dash":
        return "%02d-%02d-%04d" % (d.day, d.month, d.year)
    if style == "dmy_short":
        return "%02d/%02d/%02d" % (d.day, d.month, d.year % 100)
    raise ValueError(style)


def random_date(rng, start=dt.date(2026, 1, 5), span=330):
    return start + dt.timedelta(days=rng.randrange(span))


def line_items(rng, catalog, n):
    items = []
    for _ in range(n):
        name, lo, hi = rng.choice(catalog)
        qty = rng.choice([1, 1, 1, 2, 2, 3, 4, 5, 10])
        unit = money(rng.uniform(lo, hi))
        items.append((name, qty, unit, money(qty * unit)))
    return items


def email_for(name, domain, rng):
    first, *rest = name.lower().replace("'", "").split()
    last = rest[-1] if rest else "x"
    style = rng.choice(["first.last", "firstlast", "first_last", "flast", "first"])
    local = {"first.last": first + "." + last, "firstlast": first + last, "first_last": first + "_" + last,
             "flast": first[0] + last, "first": first + str(rng.randrange(10, 99))}[style]
    return local + "@" + domain


def pad(label, value, width=28):
    return (label + " ").ljust(width, " ") + value
