"""Score the DEV set (the documents the rules were developed against).

    python eval/run_dev.py     # writes eval/dev_results.json
"""
from common import ROOT, dump, load, summary_table

from extractguard.evaluate import evaluate

OUT = ROOT / "eval" / "dev_results.json"


def compute():
    return {"split": "dev", **evaluate(load("dev"))}


if __name__ == "__main__":
    r = compute()
    dump(r, OUT)
    print(summary_table(r))
    print("misses:", len(r["misses"]))
