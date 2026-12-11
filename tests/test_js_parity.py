"""The browser demo (docs/extractguard.js) must give exactly the same output as the Python package."""
import json
import random
import shutil
import subprocess

import pytest
from conftest import ROOT
from common import load

from extractguard import run

pytestmark = pytest.mark.skipif(shutil.which("node") is None, reason="node not installed")


def mutate(text, rng):
    ops = [lambda t: t.lower(), lambda t: t.upper(), lambda t: t.replace(":", ""), lambda t: t.replace("\n", "\n\n"),
           lambda t: "\n".join(l for i, l in enumerate(t.split("\n")) if i % 3), lambda t: t.replace(".", ","),
           lambda t: t.replace("/", "-"), lambda t: t.replace("@", " at ")]
    return rng.choice(ops)(text)


def docs():
    rows = load("dev") + load("holdout")
    rng = random.Random(3)
    rows += [{"id": "fuzz-%d" % i, "kind": d["kind"], "text": mutate(d["text"], rng)} for i, d in enumerate(rows[::3])]
    return rows


def test_python_and_javascript_agree():
    rows = docs()
    out = subprocess.run(["node", str(ROOT / "tests" / "parity.js")], input="\n".join(json.dumps(d) for d in rows),
                         capture_output=True, text=True, check=True, encoding="utf-8").stdout.splitlines()
    assert len(out) == len(rows)
    for d, line in zip(rows, out):
        js = json.loads(line)
        assert json.loads(json.dumps(run(d["text"], d["kind"]))) == js["result"], d["id"]
        assert json.loads(json.dumps(run(d["text"]))) == js["auto"], d["id"]
