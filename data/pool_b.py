"""HELD-OUT templates (pool B). Written after the extractor was frozen (see eval/FROZEN.txt).

New vendors, customers and domains; new layouts (bill/receipt style, Indian GST invoice, UK
'Invoice Ref', US statement, forwarded e-mail); new labels; Indian amounts; reply threads,
Malaysian English, new complaint wording, signature blocks and a ticket-portal export.
"""
import datetime as dt

from builder import email_for, fmt_amount, fmt_date, line_items, money, pad, random_date

VENDORS = ["Sunrise Electricals Pte Ltd", "Kampung Kraft Enterprise", "Delhi Digital Services Pvt Ltd",
           "Thames Valley Plumbing Ltd", "Copperleaf Analytics Inc", "Penang Pastry House",
           "Mumbai Freight Movers", "Oakridge Legal LLP", "Granite Peak Outfitters", "Lotus Wellness Spa"]
CUSTOMERS = ["Wei Jie Ng", "Ananya Iyer", "Thomas Becker", "Nurul Huda", "James Okafor", "Isabella Rossi",
             "Kavitha Raman", "Ethan Brooks", "Zainab Yusuf", "Liam Murphy", "Hui Min Goh", "Sanjay Patel",
             "Amira Hassan", "Noah Fischer"]
DOMAINS = ["hotmail.com", "icloud.com", "rediffmail.com", "btinternet.com", "streamyx.my", "firm.co.uk", "startup.io"]
CATALOG = [("LED panel light", 25, 140), ("Wiring works (hour)", 40, 120), ("Data analysis report", 400, 2500),
           ("Pipe repair", 60, 300), ("Wedding cake tier", 80, 400), ("Freight 20ft container", 900, 3000),
           ("Legal consultation", 150, 600), ("Hiking boots", 70, 220), ("Massage 60 min", 40, 120)]


def gold_base(rng, currency, rate):
    inv_date = random_date(rng, start=dt.date(2026, 2, 2), span=300)
    terms = rng.choice([7, 15, 30, 30, 45])
    items = line_items(rng, CATALOG, rng.randrange(1, 4))
    subtotal = money(sum(i[3] for i in items))
    tax = money(subtotal * rate / 100)
    cust = rng.choice(CUSTOMERS)
    g = {"vendor_name": rng.choice(VENDORS), "bill_to_email": email_for(cust, rng.choice(DOMAINS), rng),
         "currency": currency, "invoice_date": inv_date.isoformat(),
         "due_date": (inv_date + dt.timedelta(days=terms)).isoformat(),
         "subtotal": subtotal, "tax": tax, "total": money(subtotal + tax)}
    return g, dict(items=items, cust=cust, terms=terms, inv_date=inv_date, due=inv_date + dt.timedelta(days=terms))


def rows(items, fmt):
    return "\n".join("%d x %s @ %s = %s" % (q, n, fmt(u), fmt(a)) for n, q, u, a in items)


def inv_bill_sg(rng):
    """Singapore 'bill' layout: Bill No., Dated, GST @ 9%, Grand Total, S$ amounts."""
    g, x = gold_base(rng, "SGD", 9)
    g["invoice_number"] = "SG/%d/%04d" % (x["inv_date"].year, rng.randrange(1, 9999))
    f = lambda v: "S$" + fmt_amount(v, "en")
    ds = rng.choice(["d_mon_space", "ordinal"])
    t = "\n".join([g["vendor_name"], "UEN 2019%05dK" % rng.randrange(99999), "", "BILL", "Bill No.: " + g["invoice_number"],
                   "Dated: " + fmt_date(x["inv_date"], ds), "Payment due: " + fmt_date(x["due"], ds),
                   "Customer email: " + g["bill_to_email"], "", rows(x["items"], f), "",
                   pad("Net total", f(g["subtotal"])), pad("GST @ 9%", f(g["tax"])), pad("Grand Total", f(g["total"]))])
    return t, g


def inv_india(rng):
    """Indian GST invoice: 'Taxable value', 'IGST @ 18%', 'Total Invoice Value', rupee amounts (some in lakh grouping)."""
    g, x = gold_base(rng, "INR", 18)
    for k in ("subtotal", "tax", "total"):
        g[k] = money(g[k] * 40)
    g["tax"] = money(g["subtotal"] * 0.18)
    g["total"] = money(g["subtotal"] + g["tax"])
    g["invoice_number"] = "KA-%d-%03d" % (x["inv_date"].year, rng.randrange(1, 999))
    style = rng.choice(["lakh", "en"])
    pre = rng.choice(["₹", "Rs. ", "INR "])
    f = lambda v: pre + fmt_amount(v, style)
    t = "\n".join([g["vendor_name"], "GSTIN: 29ABCDE%04dF1Z5" % rng.randrange(9999), "TAX INVOICE",
                   "Invoice No. " + g["invoice_number"], "Invoice Date: " + fmt_date(x["inv_date"], "dmy_dash"),
                   "Due Date: " + fmt_date(x["due"], "dmy_dash"), "Billed To: " + x["cust"] + ", " + g["bill_to_email"], "",
                   pad("Taxable value", f(g["subtotal"])), pad("IGST @ 18%", f(g["tax"])),
                   pad("Total Invoice Value", f(g["total"])), "Amount in words: see attached"])
    return t, g


def inv_uk(rng):
    """UK layout: 'Invoice Ref', no colons, payment terms in days, 'Net' / 'VAT @ 20%' / 'Total payable'."""
    g, x = gold_base(rng, "GBP", 20)
    g["invoice_number"] = "GB-%05d" % rng.randrange(10000, 99999)
    f = lambda v: "£" + fmt_amount(v, "en")
    terms = "Payment terms: %d days" % x["terms"]
    t = "\n".join([g["vendor_name"], "Company no. %08d" % rng.randrange(10**7, 10**8), "", "Invoice Ref: " + g["invoice_number"],
                   "Invoice date " + fmt_date(x["inv_date"], "d_mon_space"), terms, "", "Invoice to:", x["cust"], g["bill_to_email"], "",
                   rows(x["items"], f), "", pad("Net", f(g["subtotal"])), pad("VAT @ 20%", f(g["tax"])), pad("Total payable", f(g["total"]))])
    return t, g


def inv_us_statement(rng):
    """US statement: labels without colons, month-first numeric dates, 'Sub Total', 'Tax (6.5%)', 'Total Due'."""
    g, x = gold_base(rng, "USD", 6.5)
    g["invoice_number"] = "%d-%04d" % (x["inv_date"].year, rng.randrange(1, 9999))
    f = lambda v: "$" + fmt_amount(v, "en")
    t = "\n".join([g["vendor_name"], "Statement / Invoice", "Invoice Number " + g["invoice_number"],
                   "Invoice Date " + fmt_date(x["inv_date"], "mdy_slash"), "Due Date " + fmt_date(x["due"], "mdy_slash"),
                   "Bill To", x["cust"], "Email: " + g["bill_to_email"], "", rows(x["items"], f), "",
                   pad("Sub Total", f(g["subtotal"])), pad("Tax (6.5%)", f(g["tax"])), pad("Total Due", f(g["total"]))])
    return t, g


def inv_forwarded(rng):
    """An invoice forwarded by the customer to their accounts team; all figures inside a sentence."""
    g, x = gold_base(rng, "MYR", 6)
    g["invoice_number"] = "%05d" % rng.randrange(10000, 99999)
    f = lambda v: "MYR " + fmt_amount(v, "en")
    vend_dom = g["vendor_name"].lower().split()[0] + ".com.my"
    t = ("From: %s <%s>\nTo: ap@%s\nSubject: Fwd: invoice\n\nPlease pay this one.\n\n---------- Forwarded message ---------\n"
         "From: Billing Team <billing@%s>\nTo: %s\n\nDear customer,\n\nOur invoice no. %s for %s (including SST of %s) is attached; "
         "the amount before tax is %s. It was issued on %s and is due on %s.\n\nRegards,\n%s") % (
        x["cust"], g["bill_to_email"], g["bill_to_email"].split("@")[1], vend_dom, g["bill_to_email"], g["invoice_number"],
        f(g["total"]), f(g["tax"]), f(g["subtotal"]), fmt_date(x["inv_date"], "d_month_y"), fmt_date(x["due"], "d_month_y"),
        g["vendor_name"])
    return t, g


INVOICE_TEMPLATES = [inv_bill_sg, inv_india, inv_uk, inv_us_statement, inv_forwarded]

# ---------------------------------------------------------------- support emails
ISSUES = {
    "delivery": ["my parcel not sampai yet", "the courier says the address could not be found",
                 "it is now two weeks and still nothing has reached me", "the delivery date keeps getting pushed back"],
    "damaged": ["the lamp doesn't turn on at all", "the box was crushed and the glass inside is smashed",
                "one of the legs is bent", "the item came broken"],
    "billing": ["I've been billed two times", "money was taken twice from my bank", "the discount code was not applied to my payment",
                "you charged me the wrong price"],
    "account": ["I cannot sign in since yesterday", "I never received the verification code for my login",
                "someone changed my password"],
    "other": ["does the jacket come in size XL", "can I pick up the order from your Penang store instead",
              "how do I use the warranty"],
}
ACTIONS = {
    "refund": ["I'd like a refund.", "Can refund or not?", "Please return my money."],
    "replacement": ["Please exchange it for a working one.", "Can you send a replacement unit?"],
    "cancel": ["Please cancel it.", "I no longer want it, cancel the order please."],
    "information": ["What should I do now?", "Can you update me?", "Please advise."],
    "none": ["", "FYI."],
}
URGENT = {"high": ["This is time-sensitive, it's a gift for Saturday.", "Need this fixed urgently please.", "Please reply asap."],
          "low": ["Not in a hurry.", "No rush at all."], "normal": [""]}
GREET = ["Hi,", "Hello support,", "Good day,", "Hey,"]


def gold(rng):
    name = rng.choice(CUSTOMERS)
    cat = rng.choice(list(ISSUES))
    acts = {"delivery": ["refund", "information", "cancel"], "damaged": ["refund", "replacement"],
            "billing": ["refund", "information"], "account": ["information", "none"], "other": ["information"]}[cat]
    return {"customer_name": name, "customer_email": email_for(name, rng.choice(DOMAINS), rng),
            "order_id": None if cat == "account" else "ORD-%06d" % rng.randrange(100000, 999999),
            "category": cat, "requested_action": rng.choice(acts), "urgency": rng.choice(["high", "normal", "normal", "low"])}


def body(rng, g, order_text):
    issue = rng.choice(ISSUES[g["category"]])
    s = (order_text + ": " + issue + ".") if order_text else issue[0].upper() + issue[1:] + ("?" if g["category"] == "other" else ".")
    for part in (rng.choice(ACTIONS[g["requested_action"]]), rng.choice(URGENT[g["urgency"]])):
        if part:
            s += " " + part
    return s


def em_reply_thread(rng):
    """A reply on top of an earlier message from the shop (quoted with '>')."""
    g = gold(rng)
    ot = ("Re my order " + g["order_id"]) if g["order_id"] else ""
    quoted = rng.choice(["> Thank you for contacting us. Your ticket has been received and our team will reply within 2 working days.",
                         "> We are sorry for the trouble. Could you share a photo of the item?",
                         "> Your refund request has been noted. Please allow 5-7 days."])
    t = "From: %s <%s>\nSubject: Re: Your enquiry\n\n%s\n\nThanks,\n%s\n\nOn Tue, Support <support@shopwise.my> wrote:\n%s" % (
        g["customer_name"], g["customer_email"], body(rng, g, ot), g["customer_name"], quoted)
    return t, g


def em_casual(rng):
    """Short, casual Malaysian-English message; the order number is written as a bare 6-digit number after 'order'."""
    g = gold(rng)
    ot = ("order " + g["order_id"][4:]) if g["order_id"] else ""
    t = "From: %s\n\n%s %s\n\n%s" % (g["customer_email"], rng.choice(GREET), body(rng, g, ot), g["customer_name"].split()[0] + " " + g["customer_name"].split()[-1])
    return t, g


def em_signature(rng):
    """Formal letter with a title before the name and a job title under it."""
    g = gold(rng)
    ot = ("Regarding order " + g["order_id"]) if g["order_id"] else ""
    title = rng.choice(["Dr.", "Mr.", "Ms.", "Mrs."])
    t = "From: %s\nSubject: Complaint\n\nDear Sir/Madam,\n\n%s\n\nYours sincerely,\n%s %s\n%s" % (
        g["customer_email"], body(rng, g, ot), title, g["customer_name"],
        rng.choice(["Operations Manager, Acme Sdn Bhd", "Senior Lecturer", "Owner, Goh & Co"]))
    return t, g


def em_ticket(rng):
    """Export from a ticket portal: 'Customer' and 'Contact' fields, order written as ORD/123456."""
    g = gold(rng)
    order = ("ORD/" + g["order_id"][4:]) if g["order_id"] else "n/a"
    t = "Ticket #%d | Channel: web\nCustomer: %s\nContact: %s\nOrder Ref: %s\n---\n%s" % (
        rng.randrange(10000, 99999), g["customer_name"], g["customer_email"], order, body(rng, g, ""))
    return t, g


def em_whatsapp(rng):
    """Chat transcript pasted into an e-mail: several short lines, e-mail given in brackets."""
    g = gold(rng)
    lines = ["[10:02] %s: %s" % (g["customer_name"], rng.choice(GREET))]
    if g["order_id"]:
        lines.append("[10:02] %s: order no %s" % (g["customer_name"], g["order_id"][4:]))
    lines.append("[10:03] %s: %s" % (g["customer_name"], body(rng, g, "")))
    lines.append("[10:04] %s: my email is %s" % (g["customer_name"], g["customer_email"].replace("@", " [at] ")))
    return "\n".join(lines), g


EMAIL_TEMPLATES = [em_reply_thread, em_casual, em_signature, em_ticket, em_whatsapp]
