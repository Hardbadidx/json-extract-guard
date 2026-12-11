import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))


def load(split):
    with open(ROOT / "data" / ("%s.jsonl" % split), encoding="utf-8") as f:
        return [json.loads(line) for line in f]


def rounded(x, nd=6):
    if isinstance(x, float):
        return round(x, nd)
    if isinstance(x, dict):
        return {k: rounded(v, nd) for k, v in x.items()}
    if isinstance(x, list):
        return [rounded(v, nd) for v in x]
    return x


def dump(obj, path):
    Path(path).write_text(json.dumps(rounded(obj), indent=2, ensure_ascii=False) + "\n", encoding="utf-8")


def pct(x):
    return "%.1f%%" % (100 * x)


def summary_table(report):
    rows = ["%-14s %-11s %8s %8s %8s %7s %7s" % ("type", "stage", "schema", "field", "doc", "silent", "review")]
    for kind in ("invoice", "support_email", "all"):
        for stage in ("first_pass", "final"):
            s = report[kind][stage]
            rows.append("%-14s %-11s %8s %8s %8s %7d %7d" % (kind, stage, pct(s["schema_pass_rate"]), pct(s["field_accuracy"]),
                                                          pct(s["doc_exact_rate"]), s["silent_errors"], s["needs_review"]))
    return "\n".join(rows)
