from extractguard.schema import INVOICE_SCHEMA, SUPPORT_SCHEMA, check, validate

GOOD = {"invoice_number": "INV-2026-0001", "invoice_date": "2026-03-01", "due_date": "2026-03-31",
        "vendor_name": "Harbor Print Co.", "bill_to_email": "a.b@mail.com", "currency": "MYR",
        "subtotal": 100.0, "tax": 6.0, "total": 106.0}


def codes(errs):
    return sorted((e["field"], e["code"]) for e in errs)


def test_valid_invoice_has_no_errors():
    assert check(dict(GOOD), "invoice") == []


def test_each_rule_reports_its_code():
    bad = dict(GOOD, invoice_number="inv 1", invoice_date="01/03/2026", due_date="2026-02-30", currency="RM",
               bill_to_email="A@B", subtotal="100", tax=-1.0, extra=1)
    bad.pop("vendor_name")
    got = codes(validate(bad, INVOICE_SCHEMA))
    assert got == sorted([("extra", "extra"), ("invoice_number", "pattern"), ("invoice_date", "format"),
                          ("due_date", "format"), ("currency", "enum"), ("bill_to_email", "format"),
                          ("subtotal", "type"), ("tax", "minimum"), ("vendor_name", "missing")])


def test_business_rules_sum_and_date_order():
    assert codes(check(dict(GOOD, total=107.0), "invoice")) == [("total", "sum")]
    assert codes(check(dict(GOOD, due_date="2026-02-01"), "invoice")) == [("due_date", "order")]


def test_support_order_id_may_be_null_but_not_malformed():
    ok = {"customer_name": "Grace Lim", "customer_email": "grace@x.com", "order_id": None, "category": "account",
          "requested_action": "none", "urgency": "low"}
    assert validate(ok, SUPPORT_SCHEMA) == []
    assert codes(validate(dict(ok, order_id="ORD 12345"), SUPPORT_SCHEMA)) == [("order_id", "pattern")]
    assert codes(validate(dict(ok, category="refund"), SUPPORT_SCHEMA)) == [("category", "enum")]
