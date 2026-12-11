import json
import subprocess
import sys

from conftest import ROOT


def test_cli_valid_and_needs_review(tmp_path):
    good = tmp_path / "a.txt"
    good.write_text("From: Bo Tan <bo.tan@x.com>\nMy parcel never arrived, order ORD-123456. Please refund me.\n\nThanks,\nBo Tan", encoding="utf-8")
    p = subprocess.run([sys.executable, "-m", "extractguard", str(good)], cwd=ROOT, capture_output=True, text=True)
    assert p.returncode == 0
    out = json.loads(p.stdout)
    assert out["status"] == "valid" and out["data"]["requested_action"] == "refund"
    bad = tmp_path / "b.txt"
    bad.write_text("help", encoding="utf-8")
    p = subprocess.run([sys.executable, "-m", "extractguard", str(bad), "--kind", "support_email", "--audit"], cwd=ROOT, capture_output=True, text=True)
    assert p.returncode == 2 and json.loads(p.stdout)["status"] == "needs_review"
