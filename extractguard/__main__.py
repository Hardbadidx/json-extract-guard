"""Command line: python -m extractguard FILE [--kind invoice|support_email] [--audit]

Reads a text file (or '-' for standard input), prints the JSON. Exit code 0 = schema-valid, 2 = needs review.
"""
import argparse
import json
import sys

from .repair import run


def main(argv=None):
    ap = argparse.ArgumentParser(prog="python -m extractguard", description="Extract schema-validated JSON from an invoice or support e-mail.")
    ap.add_argument("file", help="text file to read, or - for standard input")
    ap.add_argument("--kind", choices=["invoice", "support_email"], help="document type (detected if omitted)")
    ap.add_argument("--audit", action="store_true", help="also print the repair log, errors and first-pass result")
    a = ap.parse_args(argv)
    text = sys.stdin.read() if a.file == "-" else open(a.file, encoding="utf-8").read()
    res = run(text, a.kind)
    out = res if a.audit else {"kind": res["kind"], "status": res["status"], "data": res["data"], "errors": res["errors"]}
    if not a.audit:
        out["repairs"] = [r["field"] + ": " + r["why"] for r in res["repairs"]]
    print(json.dumps(out, indent=2, ensure_ascii=False))
    return 0 if res["status"] == "valid" else 2


if __name__ == "__main__":
    sys.exit(main())
