"""Score the HELD-OUT set once with the frozen extractor and record the first run.

    python eval/run_holdout.py            # first run: writes eval/holdout_first_run.json (refuses to overwrite)
    python eval/run_holdout.py --verify   # re-run and check the result matches the recorded file exactly
"""
import json
import sys
from datetime import datetime, timezone

from common import ROOT, dump, load, rounded, summary_table
from freeze import fingerprint

from extractguard.evaluate import evaluate

OUT = ROOT / "eval" / "holdout_first_run.json"


def compute():
    return {"split": "holdout", "frozen_sha256": fingerprint(), **evaluate(load("holdout"))}


def strip(d):
    return rounded({k: v for k, v in d.items() if k != "recorded_at"})


def main():
    if "--verify" in sys.argv:
        recorded = json.loads(OUT.read_text(encoding="utf-8"))
        fresh = json.loads(json.dumps(compute()))
        assert strip(recorded) == strip(fresh), "held-out results differ from the recorded first run"
        print("OK: re-run matches", OUT.name)
        return
    if OUT.exists():
        sys.exit(OUT.name + " already exists: the held-out set is run once. Use --verify to reproduce it.")
    out = compute()
    out["recorded_at"] = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")
    dump(out, OUT)
    print(summary_table(out))
    print("misses:", len(out["misses"]))


if __name__ == "__main__":
    main()
