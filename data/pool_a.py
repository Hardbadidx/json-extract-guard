"""DEV templates (pool A). The extractor was developed against documents built from these."""
import datetime as dt

from builder import email_for, fmt_amount, fmt_date, line_items, money, pad, random_date

VENDORS = ["Kedai Teknik Sdn Bhd", "Brightline Office Supplies", "Northwind Traders Ltd", "Harbor Print Co.",
           "Lumen Design Studio", "Selangor Catering Services", "Apex Cloud GmbH", "Maple & Finch LLP",
           "Orchid Logistics Pte Ltd", "Bluegum Software Pty", "Riverstone Media", "Tanjung Builders Sdn Bhd"]
CUSTOMERS = ["Aisyah Rahman", "Daniel Wong", "Priya Nair", "Marcus Lee", "Siti Hajar", "Oliver Schmidt",
             "Emily Carter", "Arjun Mehta", "Nur Izzati", "Lucas Martin", "Grace Lim", "Hafiz Ismail",
             "Chloe Dubois", "Ravi Kumar", "Mei Ling Tan", "Jonas Weber", "Sarah O'Neil", "Farah Aziz"]
DOMAINS = ["gmail.com", "outlook.com", "yahoo.com", "company.my", "acme-corp.com", "mail.de", "proton.me"]
CATALOG = [("Laptop stand", 30, 90), ("Printer toner", 40, 160), ("Consulting (hour)", 80, 250),
           ("Website hosting (month)", 15, 60), ("Office chair", 120, 600), ("Catering per pax", 8, 35),
           ("Design revision", 50, 300), ("Cloud storage 1TB", 5, 20), ("Delivery fee", 5, 40),
           ("A4 paper (box)", 18, 45), ("Annual licence", 300, 1500)]

CUR = {
    "MYR": [("RM ", "", "en"), ("MYR ", "", "en"), ("RM", "", "en")],
    "USD": [("$", "", "en"), ("USD ", "", "en")],
    "EUR": [("", " EUR", "eu"), ("€", "", "eu"), ("EUR ", "", "eu")],
    "GBP": [("£", "", "en"), ("GBP ", "", "en")],
    "SGD": [("S$", "", "en"), ("SGD ", "", "en")],
}
TAX = {"MYR": [("SST", 6), ("SST", 8)], "USD": [("Sales Tax", 7.25), ("Sales tax", 8)],
       "EUR": [("VAT", 19), ("VAT", 20)], "GBP": [("VAT", 20)], "SGD": [("GST", 9)]}


def money_str(x, cur, style):
    pre, post, num = style
    return pre + fmt_amount(x, num) + post


def invoice_gold(rng, currency):
    inv_date = random_date(rng)
    terms = rng.choice([14, 30, 30, 45, 60])
    items = line_items(rng, CATALOG, rng.randrange(1, 5))
    subtotal = money(sum(i[3] for i in items))
    tax_label, rate = rng.choice(TAX[currency])
    tax = money(subtotal * rate / 100)
    cust = rng.choice(CUSTOMERS)
    gold = {
        "vendor_name": rng.choice(VENDORS),
        "bill_to_email": email_for(cust, rng.choice(DOMAINS), rng),
        "currency": currency,
        "invoice_date": inv_date.isoformat(),
        "due_date": (inv_date + dt.timedelta(days=terms)).isoformat(),
        "subtotal": subtotal, "tax": tax, "total": money(subtotal + tax),
    }
    return gold, dict(items=items, cust=cust, terms=terms, tax_label=tax_label, rate=rate, inv_date=inv_date)


def items_block(items, cur, style):
    rows = [pad("Description", "Qty   Unit price      Amount", 30)]
    for name, qty, unit, amt in items:
        rows.append(pad(name, "%-5d %-15s %s" % (qty, money_str(unit, cur, style), money_str(amt, cur, style)), 30))
    return "\n".join(rows)


def inv_classic(rng):
    """Malaysian-style tax invoice with a header block, item table and labelled totals."""
    cur = rng.choice(["MYR", "MYR", "SGD"])
    g, x = invoice_gold(rng, cur)
    st = rng.choice(CUR[cur])
    g["invoice_number"] = "INV-%d-%04d" % (x["inv_date"].year, rng.randrange(1, 9999))
    shown_no = g["invoice_number"].lower() if rng.random() < 0.2 else g["invoice_number"]
    ds = rng.choice(["dmy_slash", "iso", "d_mon_y", "d_month_y"])
    due = dt.date.fromisoformat(g["due_date"])
    lines = [g["vendor_name"], "No. %d, Jalan %s, Kuala Lumpur" % (rng.randrange(1, 99), rng.choice(["Ampang", "Raja Chulan", "Tun Razak"])),
             "Tax ID: %d" % rng.randrange(10**9, 10**10), "", "TAX INVOICE", "",
             "Invoice No: " + shown_no, "Invoice Date: " + fmt_date(x["inv_date"], ds),
             "Due Date: " + fmt_date(due, ds), "", "Bill To: " + x["cust"], g["bill_to_email"], "",
             items_block(x["items"], cur, st), ""]
    if rng.random() < 0.3:
        lines.append("Tax rate: %g%%" % x["rate"])
    lines += [pad("Subtotal:", money_str(g["subtotal"], cur, st)),
             pad("%s %g%%:" % (x["tax_label"], x["rate"]), money_str(g["tax"], cur, st)),
             pad("Total:", money_str(g["total"], cur, st)), "", "Total items: %d" % len(x["items"]),
             "Thank you for your business."]
    return "\n".join(lines), g


def inv_us(rng):
    """US-style invoice: 'Invoice #', month-name or month-first dates, payment terms instead of a due date."""
    g, x = invoice_gold(rng, "USD")
    st = rng.choice(CUR["USD"])
    g["invoice_number"] = str(rng.randrange(10000, 99999))
    ds = rng.choice(["month_d_y", "mdy_slash"])
    lines = [g["vendor_name"], "%d Market Street, Suite %d" % (rng.randrange(10, 999), rng.randrange(1, 40)), "",
             "INVOICE", "Invoice #: " + g["invoice_number"], "Date: " + fmt_date(x["inv_date"], ds),
             "Terms: Net %d" % x["terms"], "", "Billed to:", x["cust"], g["bill_to_email"], "",
             items_block(x["items"], "USD", st), "",
             pad("Subtotal", money_str(g["subtotal"], "USD", st)),
             pad("%s (%g%%)" % (x["tax_label"], x["rate"]), money_str(g["tax"], "USD", st)),
             pad("Amount Due", money_str(g["total"], "USD", st))]
    return "\n".join(lines), g


def inv_eu(rng):
    """European invoice: dotted dates, '1.234,50 EUR' amounts, 'Net amount' / 'VAT' / 'Total amount'."""
    g, x = invoice_gold(rng, "EUR")
    st = rng.choice(CUR["EUR"])
    g["invoice_number"] = "RE-%d-%03d" % (x["inv_date"].year, rng.randrange(1, 999))
    due = dt.date.fromisoformat(g["due_date"])
    lines = [g["vendor_name"], "Hauptstrasse %d, Berlin" % rng.randrange(1, 200), "VAT ID: DE%d" % rng.randrange(10**8, 10**9), "",
             "Invoice", "Invoice number: " + g["invoice_number"], "Issue date: " + fmt_date(x["inv_date"], "dmy_dot"),
             "Due date: " + fmt_date(due, "dmy_dot"), "Customer: " + x["cust"] + " (" + g["bill_to_email"] + ")", "",
             items_block(x["items"], "EUR", st), "",
             pad("Net amount", money_str(g["subtotal"], "EUR", st)),
             pad("VAT %g%%" % x["rate"], money_str(g["tax"], "EUR", st)),
             pad("Total amount", money_str(g["total"], "EUR", st))]
    return "\n".join(lines), g


def inv_prose(rng):
    """An invoice sent as an email: all fields inside sentences."""
    cur = rng.choice(["GBP", "MYR", "USD"])
    g, x = invoice_gold(rng, cur)
    st = rng.choice(CUR[cur])
    g["invoice_number"] = "INV-%04d" % rng.randrange(1000, 9999)
    due = dt.date.fromisoformat(g["due_date"])
    ds = "d_month_y" if cur != "USD" else "month_d_y"
    dom = g["vendor_name"].lower().split()[0].replace("&", "") + ".com"
    body = ("From: %s <billing@%s>\nTo: %s\nSubject: Invoice %s\n\nHi %s,\n\n"
            "Please find invoice %s dated %s for our recent work. "
            "The subtotal is %s plus %s of %s, so the total due is %s. "
            "Payment is due by %s.\n\nKind regards,\nAccounts team") % (
        g["vendor_name"], dom, g["bill_to_email"], g["invoice_number"], x["cust"].split()[0],
        g["invoice_number"], fmt_date(x["inv_date"], ds), money_str(g["subtotal"], cur, st), x["tax_label"],
        money_str(g["tax"], cur, st), money_str(g["total"], cur, st), fmt_date(due, ds))
    return body, g


def inv_partial(rng):
    """Like the classic layout, but one of subtotal / tax / total lines is missing (the repair loop must derive it)."""
    text, g = inv_classic(rng)
    drop = rng.choice(["Subtotal:", "Total:", "SST", "GST"])
    lines = [ln for ln in text.split("\n") if not ln.startswith(drop)]
    if drop in ("SST", "GST"):
        lines = [ln for ln in lines if not ln.startswith("SST") and not ln.startswith("GST")]
        lines.insert(lines.index(next(l for l in lines if l.startswith("Total:"))), "(Prices include tax at the rate shown on our website)")
        # the tax line is missing, so derive it from the totals
    return "\n".join(lines), g


INVOICE_TEMPLATES = [inv_classic, inv_us, inv_eu, inv_prose, inv_partial]

# ---------------------------------------------------------------- support emails
ISSUES = {
    "delivery": ["my parcel still hasn't arrived", "the order has not been delivered yet",
                 "tracking shows no update for over a week", "the courier marked it delivered but I never got it"],
    "damaged": ["the item arrived broken", "the screen was cracked when I opened the box",
                "the package was damaged and the mug inside is chipped", "it stopped working after one day, it seems faulty"],
    "billing": ["I was charged twice for the same order", "the amount on my invoice is wrong",
                "I think I was overcharged for shipping", "there is a payment on my card I do not recognise"],
    "account": ["I can't log in to my account", "the password reset link doesn't work",
                "my account is locked after too many attempts"],
    "other": ["do you ship to Sabah", "can I change the colour of the chair I ordered",
              "is the laptop stand compatible with a 17 inch laptop"],
}
ACTIONS = {
    "refund": ["Please refund me.", "I would like my money back.", "Can you issue a refund?"],
    "replacement": ["Please send a replacement.", "Could you replace it?", "I'd like a new one sent out."],
    "cancel": ["Please cancel the order.", "I want to cancel this order."],
    "information": ["Can you tell me what is going on?", "Could you let me know the status?", "Please let me know."],
    "none": ["", "Just letting you know."],
}
URGENT = {"high": ["This is urgent.", "Please treat this as urgent, I need it by tomorrow.", "I need this sorted ASAP."],
          "low": ["No rush on this.", "Whenever you get a chance is fine."],
          "normal": [""]}
GREET = ["Hi team,", "Hello,", "Dear Customer Service,", "Hi there,"]
SIGN = ["Thanks,", "Regards,", "Best,", "Thank you,", "Cheers,"]


def email_gold(rng):
    name = rng.choice(CUSTOMERS)
    cat = rng.choice(list(ISSUES))
    acts = {"delivery": ["refund", "information", "cancel"], "damaged": ["refund", "replacement"],
            "billing": ["refund", "information"], "account": ["information", "none"], "other": ["information", "cancel"]}[cat]
    act = rng.choice(acts)
    urg = rng.choice(["high", "normal", "normal", "low"])
    gold = {"customer_name": name, "customer_email": email_for(name, rng.choice(DOMAINS), rng),
            "order_id": None if cat == "account" else "ORD-%06d" % rng.randrange(100000, 999999),
            "category": cat, "requested_action": act, "urgency": urg}
    return gold


def body_text(rng, g, order_phrase):
    issue = rng.choice(ISSUES[g["category"]])
    parts = []
    if order_phrase:
        parts.append("I'm writing about %s: %s." % (order_phrase, issue))
    else:
        parts.append(issue[0].upper() + issue[1:] + ("?" if g["category"] == "other" else "."))
    a = rng.choice(ACTIONS[g["requested_action"]])
    if a:
        parts.append(a)
    u = rng.choice(URGENT[g["urgency"]])
    if u:
        parts.append(u)
    return " ".join(parts)


def em_header(rng):
    """Full email header with display name; order id written as ORD-123456."""
    g = email_gold(rng)
    op = ("order " + g["order_id"]) if g["order_id"] else ""
    shown = g["customer_email"]
    if rng.random() < 0.2:
        shown = shown[0].upper() + shown[1:].replace("@g", "@G").replace("@o", "@O").replace("@y", "@Y")
    t = "From: %s <%s>\nTo: support@shopwise.my\nSubject: Help with my order\n\n%s\n\n%s\n\n%s\n%s" % (
        g["customer_name"], shown, rng.choice(GREET), body_text(rng, g, op), rng.choice(SIGN), g["customer_name"])
    return t, g


def em_plain_from(rng):
    """'From:' with only the address; the name appears in the sign-off."""
    g = email_gold(rng)
    op = ("my order (%s)" % g["order_id"]) if g["order_id"] else ""
    t = "From: %s\nSubject: %s\n\n%s\n\n%s\n\n%s\n%s" % (
        g["customer_email"], rng.choice(["Order problem", "Question", "Complaint", "Account help"]),
        rng.choice(GREET), body_text(rng, g, op), rng.choice(SIGN), g["customer_name"])
    return t, g


def em_hash_order(rng):
    """Order number written as '#123456' or 'order number 123456'; sign-off with a dash."""
    g = email_gold(rng)
    if g["order_id"]:
        digits = g["order_id"][4:]
        op = rng.choice(["order #" + digits, "order number " + digits, "order no. " + digits])
    else:
        op = ""
    t = "From: %s <%s>\n\n%s %s\n\n- %s" % (
        g["customer_name"].split()[0], g["customer_email"], rng.choice(GREET), body_text(rng, g, op), g["customer_name"])
    return t, g


def em_contact_form(rng):
    """Web contact form: labelled fields, message underneath."""
    g = email_gold(rng)
    order = g["order_id"] or "-"
    if g["order_id"] and rng.random() < 0.3:
        order = "ord " + g["order_id"][4:]
    t = "New message from the contact form\nName: %s\nEmail: %s\nOrder number: %s\nMessage:\n%s" % (
        g["customer_name"], g["customer_email"], order, body_text(rng, g, ""))
    return t, g


def em_inline(rng):
    """No headers: the writer gives their name and address inside the text."""
    g = email_gold(rng)
    op = ("order %s" % g["order_id"]) if g["order_id"] else ""
    shown = g["customer_email"]
    if rng.random() < 0.4:
        local, dom = shown.split("@")
        shown = local + " at " + dom.replace(".", " dot ")
    t = "%s My name is %s. %s You can reach me at %s." % (
        rng.choice(GREET), g["customer_name"], body_text(rng, g, op), shown)
    return t, g


EMAIL_TEMPLATES = [em_header, em_plain_from, em_hash_order, em_contact_form, em_inline]
