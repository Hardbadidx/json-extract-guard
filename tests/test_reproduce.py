"""Every recorded number must come out of the code again."""
import json
import re

from common import ROOT, load, rounded
from freeze import fingerprint

from extractguard.evaluate import evaluate


def test_frozen_code_is_unchanged():
    recorded = re.search(r"sha256: ([0-9a-f]{64})", (ROOT / "eval" / "FROZEN.txt").read_text()).group(1)
    assert fingerprint() == recorded


def test_dev_results_reproduce():
    rec = json.loads((ROOT / "eval" / "dev_results.json").read_text(encoding="utf-8"))
    fresh = rounded(json.loads(json.dumps({"split": "dev", **evaluate(load("dev"))})))
    assert fresh == rec
    assert rec["all"]["final"]["field_accuracy"] == 1.0


def test_holdout_first_run_reproduces():
    import run_holdout
    rec = json.loads(run_holdout.OUT.read_text(encoding="utf-8"))
    fresh = json.loads(json.dumps(run_holdout.compute()))
    assert run_holdout.strip(rec) == run_holdout.strip(fresh)
    assert rec["frozen_sha256"] == fingerprint()


def test_headline_numbers():
    h = json.loads((ROOT / "eval" / "holdout_first_run.json").read_text(encoding="utf-8"))["all"]
    assert (round(h["first_pass"]["schema_pass_rate"], 3), round(h["final"]["schema_pass_rate"], 3)) == (0.2, 0.65)
    assert round(h["final"]["field_accuracy"], 3) == 0.766
    assert (h["final"]["silent_errors"], h["final"]["needs_review"]) == (63, 84)


def test_diagnostics_and_site_data_match():
    import build_site_data
    import diagnostics
    rec = json.loads((ROOT / "eval" / "diagnostics.json").read_text(encoding="utf-8"))
    assert rounded(json.loads(json.dumps({"dev": diagnostics.analyse("dev"), "holdout": diagnostics.analyse("holdout")}))) == rec
    assert (ROOT / "docs" / "site_data.js").read_text(encoding="utf-8") == build_site_data.render()
