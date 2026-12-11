# JSON Extract Guard

Turns semi-structured text (invoices and customer-support e-mails) into JSON that must pass a schema, using rules plus a validate-and-repair loop, and marks anything it cannot fix as **needs review** instead of passing it on.

[![CI](https://github.com/Hardbadidx/json-extract-guard/actions/workflows/ci.yml/badge.svg)](https://github.com/Hardbadidx/json-extract-guard/actions/workflows/ci.yml)

**Live demo (runs in your browser, nothing is uploaded):** https://hardbadidx.github.io/json-extract-guard/

![JSON Extract Guard: a held-out Indian GST invoice that passes the schema but has a wrong subtotal and tax](docs/screenshot.png)

## The problem

LLM applications are often asked to turn messy text into JSON that another program will use: an invoice into accounting fields, a complaint e-mail into a ticket. Two things go wrong. The JSON may not match the expected schema, and, more quietly, it may match the schema while holding wrong values.

- JSON Schema has become the standard way to describe the expected output, and constrained decoding is now the main way to enforce it, yet a benchmark of about 10,000 real-world schemas found that existing constrained-decoding frameworks still have clear gaps in which schema features they support and how efficiently (Geng et al., 2025).
- Schema-valid is not the same as correct. In the Structured Output Benchmark, every model produced valid JSON more than 84% of the time, but value accuracy trailed JSON validity by 15 to 25 percentage points; one model reached 99.97% valid JSON on text but only 48.6% perfectly correct responses (Singh et al., 2026).
- Forcing a strict format can also change the content: Tam et al. (2024) found that format restrictions such as JSON mode lowered LLM reasoning performance, and that parsing errors could be reduced with corrective prompting.

So an LLM application engineer needs a guard around extraction: a schema, checks the schema cannot express, targeted repairs that are logged, and an honest measurement of how often "valid" output is still wrong. This project builds that guard around a transparent rule-based extractor, so every step can be inspected and tested offline. The same validate-and-repair loop could wrap an LLM extractor.

## What it does

1. **Extracts** raw field text with rules: labelled lines ("Invoice Date:", "Subtotal", "VAT 19%"), then sentence patterns ("Please find invoice INV-3145 dated 14 March 2026..."), letterhead and sign-off conventions, and keyword rules for the e-mail category, requested action and urgency.
2. **Coerces** each field once, with a single default reading: dates to `YYYY-MM-DD` (day-first, or month-first for US-dollar invoices), amounts in `1,234.50`, `1.234,50` or `1 234,50` style to numbers (percentages are skipped), currency symbols to ISO codes.
3. **Validates** against two JSON schemas (`extractguard/schema.py`: 9 invoice fields, 6 support-e-mail fields) with a small validator written from scratch (types, required, enum, pattern, date and e-mail formats, minimum, no extra fields), plus two business rules the schema cannot express: subtotal + tax must equal the total, and the due date cannot be before the issue date.
4. **Repairs only what failed**, up to 3 rounds. Each repair is triggered by a specific error code and written to an audit log, for example: payment terms ("Net 30") turned into a due date; a missing total, tax or subtotal derived from the other two; totals that do not add up corrected only if the corrected figure actually appears in the document; both dates re-read month-first when the due date came out before the issue date; e-mail addresses cleaned (case, brackets, "name at mail dot com"); order numbers normalised to `ORD-123456`.
5. **Refuses to guess further.** If errors remain, the output is returned with status `needs_review` and the list of failing fields.

The browser demo (`docs/extractguard.js`) is a second implementation of the whole pipeline; a test checks that it gives exactly the same output as the Python package on all 540 dev and held-out documents plus 180 randomly altered copies.

## How to use it

Requires Python 3.10+. The package uses only the standard library.

```bash
git clone https://github.com/Hardbadidx/json-extract-guard
cd json-extract-guard
python -m extractguard my_invoice.txt            # prints JSON; exit code 0 = valid, 2 = needs review
python -m extractguard email.txt --kind support_email --audit   # also shows raw values, first pass and repair log
```

```python
from extractguard import run

result = run(open("my_invoice.txt", encoding="utf-8").read())
if result["status"] == "valid":
    save(result["data"])
else:
    send_to_human(result["data"], result["errors"])
for r in result["repairs"]:
    print(r["field"], r["from"], "->", r["to"], ":", r["why"])
```

Experiments and tests:

```bash
pip install -r requirements.txt
python -m pytest -q                       # 53 tests, no API key, no downloads
python data/generate.py                   # rebuild the dev documents (and: python data/generate.py holdout)
python eval/run_dev.py                    # score the dev set
python eval/run_holdout.py --verify       # reproduce the recorded held-out run
python eval/diagnostics.py                # repair counts and miss analysis
```

## How accurate is it?

**Method.** The dev set is 300 synthetic documents (150 invoices in 5 layouts, 150 support e-mails in 5 styles) with the correct JSON for each. I wrote and tuned the rules on it until every field was right, then **froze** the extractor (SHA-256 of the six source files in `eval/FROZEN.txt`, checked by a test). Only after that I wrote the **held-out set**: 240 documents from 10 new templates with new vendors, names and domains, and layouts the rules had never seen (a Singapore "Bill No." layout, an Indian GST invoice, a UK "Invoice Ref" layout, a US statement, a forwarded invoice e-mail; reply threads, casual Malaysian-English messages, formal signatures, a ticket-portal export, a chat transcript). It was run **once**; the result is in `eval/holdout_first_run.json`.

A field counts as correct only if it equals the gold value exactly (amounts within 0.005). "First pass" is extraction and coercion without the repair loop. "Valid but wrong" means the output passed the schema and business rules but at least one field is wrong.

**All documents**

| | Dev, first pass | Dev, with repair loop | Held-out, first pass | Held-out, with repair loop (first and only run) |
|---|---|---|---|---|
| Schema-valid | 56.7% | 100.0% | 20.0% (95% CI 15.4% to 25.4%) | **65.0%** (59.2% to 70.8%) |
| Field accuracy | 94.1% (2,250 fields) | 100.0% | 64.4% (1,800 fields) | **76.6%** (74.6% to 78.6%) |
| Documents with every field right | 56.7% | 100.0% | 14.6% | 38.8% |
| Valid but wrong | 0 | 0 | 13 | **63 of 156 valid (40.4%)** |
| Sent to review | 130 | 0 | 192 | 84 of 240 |

**By document type (held-out, with repair loop)**

| | Schema-valid | Field accuracy | Every field right | Valid but wrong | Needs review |
|---|---|---|---|---|---|
| Invoices (120) | 79.2% | 81.4% | 60.0% | 23 | 25 |
| Support e-mails (120) | 50.8% | 69.4% | 17.5% | 40 | 59 |

**What the numbers say**

- **The 100% on dev only shows the rules fit the layouts they were written for.** On new layouts field accuracy fell to 76.6%, and only 38.8% of held-out documents had every field right.
- **The repair loop did real work.** It raised held-out schema validity from 20.0% to 65.0% and field accuracy from 64.4% to 76.6%, and it never broke a document that was already correct (0 cases on dev and held-out).
- **But schema-valid is not correct.** The loop turned 108 invalid held-out documents into valid ones; 58 were fully correct and **50 still had a wrong field**. Overall, 63 of the 156 valid held-out outputs (40.4%) were valid but wrong. This is the same gap the Structured Output Benchmark reports for LLMs.
- **Four held-out layouts were handled perfectly or nearly:** Singapore bills, UK "Invoice Ref" and US statements reached 100% field accuracy; reply threads reached 100% schema-valid (86.8% field accuracy).

**Known misses (held-out)**

- **Indian GST invoices (24 documents, 23 valid but wrong).** The `GSTIN: 29ABCDE...` registration line starts with "GST", so it was read as the tax line and its last digit became the tax (for example 5 instead of 20,828.30). "Taxable value" is not a known subtotal label, so the loop **derived** the subtotal as total minus that wrong tax, which made the sums agree and the document pass. Amounts written in Indian lakh grouping (`₹1,23,450.00`) were also mis-read: all 9 such documents got a wrong total.
- **Forwarded invoice e-mails (24, all sent to review).** The vendor came from the forwarding person's `From:` line, the bill-to address from the internal `To:` line, and the figures inside sentences ("for MYR 7,164.09 (including SST of ...)", "the amount before tax is ...") matched none of the sentence patterns.
- **Customer names (56/120 right).** With no "Name:" label or recognised sign-off, the loop guessed names from addresses (`hui.goh@...` became "Hui Goh" instead of "Hui Min Goh"); titles like "Ms." in signatures and chat-style lines (`[10:02] Zainab Yusuf: ...`) were not recognised.
- **Order numbers (83/120).** Bare numbers ("order 991008") and `ORD/123456` were not matched, so `order_id` came out as `null`, which the schema allows: a silent error.
- **Category, action and urgency (90, 82 and 93 of 120).** New wording ("billed two times", "doesn't turn on", "exchange it", "time-sensitive", "Not in a hurry") missed the keyword lists, and quoted text in reply threads ("Your refund request has been noted") was read as the customer's request.
- **Chat transcripts (24, all sent to review):** the address was written as `name [at] domain.com`, which the cleaner did not handle.

## Limitations

- **All documents are synthetic.** They were generated from templates written by the same author as the rules, so the held-out set tests new wording and layouts, not real-world variety, OCR noise or scanned PDFs.
- **Rule-based extraction does not generalise well**, as the held-out drop shows. In practice an LLM or a trained model would do the first extraction; the validate-and-repair loop and the evaluation method are the reusable parts.
- **Repairs that derive values can hide errors.** Deriving a missing field from the others always satisfies the sum rule, so it cannot be checked by that rule. A stricter policy would send derived values to review, trading coverage for fewer silent errors.
- **Only two fixed schemas**, no line items and no nested objects. The validator covers the JSON Schema features these schemas use, not the full specification.
- **The month-first rule for US-dollar invoices and day-first elsewhere** is a heuristic; an ambiguous date such as 03/04/2026 on a non-US invoice will be read day-first.

## Project layout

```text
json-extract-guard/
├── extractguard/
│   ├── parse.py         # amounts, dates, e-mail cleaning                       (frozen)
│   ├── schema.py        # the two JSON schemas, validator, business rules       (frozen)
│   ├── extract.py       # stage 1: rule-based field extraction                  (frozen)
│   ├── coerce.py        # stage 2: one default typed reading per field          (frozen)
│   ├── repair.py        # stage 3: validate -> repair -> validate, audit log    (frozen)
│   ├── evaluate.py      # field accuracy, schema pass rate, silent errors, CIs  (frozen)
│   └── __main__.py      # command line
├── data/
│   ├── builder.py       # shared helpers (amount and date styles)
│   ├── pool_a.py        # dev templates
│   ├── pool_b.py        # held-out templates, written after the freeze
│   ├── generate.py      # builds dev.jsonl and holdout.jsonl
│   └── dev.jsonl, holdout.jsonl
├── eval/
│   ├── run_dev.py, run_holdout.py, diagnostics.py, freeze.py, build_site_data.py, common.py
│   ├── FROZEN.txt       # when the extractor was frozen + its SHA-256
│   └── dev_results.json, holdout_first_run.json, diagnostics.json
├── docs/                # browser version (extractguard.js), page data, screenshot
├── index.html           # live demo (GitHub Pages)
├── tests/               # 53 pytest tests, incl. Python/JavaScript parity and reproduction of every result file
└── .github/workflows/ci.yml
```

## How this was built

I designed and directed this project and built it with Claude (Anthropic's AI assistant) as a coding partner. Every number above comes from the code and data in this repository and can be reproduced with the tests.

Kshitij Gund · [LinkedIn](https://www.linkedin.com/in/kshitijgund22)

## References

Geng, S., Cooper, H., Moskal, M., Jenkins, S., Berman, J., Ranchin, N., West, R., Horvitz, E., & Nori, H. (2025). *JSONSchemaBench: A rigorous benchmark of structured outputs for language models* (arXiv:2501.10868). arXiv. https://doi.org/10.48550/arXiv.2501.10868

Singh, A. K., Khurdula, H. V., Khemlani, Y. D., & Agarwal, V. (2026). *The Structured Output Benchmark: A multi-source benchmark for evaluating structured output quality in large language models* (arXiv:2604.25359). arXiv. https://doi.org/10.48550/arXiv.2604.25359

Tam, Z. R., Wu, C.-K., Tsai, Y.-L., Lin, C.-Y., Lee, H.-y., & Chen, Y.-N. (2024). Let me speak freely? A study on the impact of format restrictions on large language model performance. In *Proceedings of the 2024 Conference on Empirical Methods in Natural Language Processing: Industry Track* (pp. 1218–1236). Association for Computational Linguistics. https://doi.org/10.18653/v1/2024.emnlp-industry.91
