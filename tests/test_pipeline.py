"""Behaviour of the extract -> validate -> repair loop on small hand-written documents."""
from extractguard import detect_kind, run

CLASSIC = """Harbor Print Co.
Tax ID: 1234567890
TAX INVOICE
Invoice No: inv-2026-0042
Invoice Date: 05/03/2026
Due Date: 04/04/2026
Bill To: Grace Lim
grace.lim@gmail.com
Tax rate: 6%
Subtotal:   RM 1,000.00
SST 6%:     RM 60.00
Total:      RM 1,060.00
Total items: 2"""


def test_classic_invoice_with_traps():
    r = run(CLASSIC)
    assert r["kind"] == "invoice" and r["status"] == "valid"
    assert r["data"] == {"invoice_number": "INV-2026-0042", "vendor_name": "Harbor Print Co.",
                         "bill_to_email": "grace.lim@gmail.com", "currency": "MYR", "invoice_date": "2026-03-05",
                         "due_date": "2026-04-04", "subtotal": 1000.0, "tax": 60.0, "total": 1060.0}
    assert not r["first_pass"]["valid"]  # lower-case invoice number fails the pattern first
    assert [x["field"] for x in r["repairs"]] == ["invoice_number"]


def test_missing_total_is_derived_and_logged():
    r = run(CLASSIC.replace("Total:      RM 1,060.00\n", ""))
    assert r["data"]["total"] == 1060.0
    assert any(x["field"] == "total" and "derived" in x["why"] for x in r["repairs"])


def test_sum_mismatch_is_repaired_only_with_evidence_in_the_document():
    # the 'Tax' label points at the wrong line (a tax rate with an amount), the real tax amount is elsewhere
    doc = CLASSIC.replace("SST 6%:     RM 60.00", "Tax: 6.00 (rate)\nSST 6%:     RM 60.00")
    r = run(doc)
    assert r["status"] == "valid" and r["data"]["tax"] == 60.0
    # without the real figure anywhere in the text, the loop must not invent one
    r2 = run(doc.replace("SST 6%:     RM 60.00\n", ""))
    assert r2["status"] == "needs_review"
    assert [e["code"] for e in r2["errors"]] == ["sum"]


def test_payment_terms_become_a_due_date():
    doc = "Acme Ltd\nINVOICE\nInvoice #: 5521\nDate: 2026-01-20\nTerms: Net 15\nBilled to:\nx.y@mail.com\nSubtotal $10.00\nSales tax $1.00\nAmount Due $11.00"
    r = run(doc)
    assert r["data"]["due_date"] == "2026-02-04" and r["data"]["currency"] == "USD" and r["status"] == "valid"


def test_day_month_swap_is_caught_by_the_date_order_rule():
    doc = "Shop\nInvoice No: A-100\nInvoice Date: 03/04/2026\nDue Date: 03/05/2026\nBill To: a@b.com\nSubtotal: £10.00\nVAT: £2.00\nTotal: £12.00"
    assert run(doc)["data"]["invoice_date"] == "2026-04-03"  # day-first, consistent, kept
    doc2 = doc.replace("03/05/2026", "04/02/2026")            # day-first gives a due date before the issue date
    r = run(doc2)
    assert (r["data"]["invoice_date"], r["data"]["due_date"]) == ("2026-03-04", "2026-04-02")
    assert any("month-first" in x["why"] for x in r["repairs"])


def test_support_email_full():
    doc = "From: Grace <GRACE.LIM@Gmail.com>\nSubject: help\n\nHi team, my order ord 123456 arrived broken. Please send a replacement. No rush.\n\nThanks,\nGrace Lim"
    r = run(doc)
    assert r["kind"] == "support_email" and r["status"] == "valid"
    assert r["data"] == {"customer_name": "Grace Lim", "customer_email": "grace.lim@gmail.com", "order_id": "ORD-123456",
                         "category": "damaged", "requested_action": "replacement", "urgency": "low"}
    assert {x["field"] for x in r["repairs"]} == {"customer_email", "order_id"}


def test_obfuscated_address_and_name_guess():
    r = run("Hello, I can't log in to my account. Write to me at mei.tan at proton dot me", "support_email")
    assert r["data"]["customer_email"] == "mei.tan@proton.me"
    assert r["data"]["customer_name"] == "Mei Tan"
    assert r["data"]["order_id"] is None and r["data"]["category"] == "account"


def test_unfixable_document_is_flagged_not_passed():
    r = run("hello, something is wrong, help", "support_email")
    assert r["status"] == "needs_review"
    assert {e["field"] for e in r["errors"]} == {"customer_name", "customer_email"}


def test_negated_urgency():
    r = run("From: A B <a.b@x.com>\nThis is not urgent, but where is my parcel? Order ORD-111222.\n\nRegards,\nAmy Brown")
    assert r["data"]["urgency"] == "low" and r["data"]["category"] == "delivery"


def test_detect_kind():
    assert detect_kind(CLASSIC) == "invoice"
    assert detect_kind("Hi, my parcel never arrived. Regards, Bo") == "support_email"
