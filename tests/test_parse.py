import pytest

from extractguard.parse import add_days, clean_email, is_ambiguous_numeric_date, money_tokens, parse_amount, parse_date


@pytest.mark.parametrize("s,v", [
    ("RM 1,234.50", 1234.5), ("1.234,50 EUR", 1234.5), ("$80", 80.0), ("£0.99", 0.99), ("1 234,50", 1234.5),
    ("USD 12,000", 12000.0), ("12.000", 12000.0), ("S$7.5", 7.5), ("no number", None), (None, None),
])
def test_parse_amount(s, v):
    assert parse_amount(s) == v


def test_money_tokens_skip_percentages():
    assert money_tokens("SST 6%:  RM 29.14") == ["29.14"]
    assert money_tokens("Tax rate: 6 %") == []


@pytest.mark.parametrize("s,v", [
    ("2026-03-04", "2026-03-04"), ("04/03/2026", "2026-03-04"), ("04.03.2026", "2026-03-04"),
    ("4 March 2026", "2026-03-04"), ("March 4, 2026", "2026-03-04"), ("04-Mar-2026", "2026-03-04"),
    ("4th of March 2026", "2026-03-04"), ("25/12/26", "2026-12-25"), ("12/25/2026", "2026-12-25"),
    ("31/02/2026", None), ("Net 30", None),
])
def test_parse_date(s, v):
    assert parse_date(s) == v


def test_month_first_only_changes_ambiguous_dates():
    assert parse_date("04/03/2026", month_first=True) == "2026-04-03"
    assert parse_date("25/03/2026", month_first=True) == "2026-03-25"
    assert is_ambiguous_numeric_date("04/03/2026") and not is_ambiguous_numeric_date("25/03/2026")
    assert not is_ambiguous_numeric_date("03/03/2026")


def test_add_days_crosses_month_and_year():
    assert add_days("2026-12-20", 30) == "2027-01-19"
    assert add_days("2028-02-28", 1) == "2028-02-29"


@pytest.mark.parametrize("s,v", [
    ("mailto:Jane.Tan@Mail.com.", "jane.tan@mail.com"), ("<a.b@x.my>", "a.b@x.my"),
    ("jane_tan at gmail dot com", "jane_tan@gmail.com"), ("jane (at) mail (dot) co (dot) uk", "jane@mail.co.uk"),
    ("not an email", None),
])
def test_clean_email(s, v):
    assert clean_email(s) == v
