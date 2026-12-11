"""Scoring: field-level accuracy against gold, schema pass rate, and silent errors."""
import random

from .repair import run


def same(a, b):
    if isinstance(a, (int, float)) and not isinstance(a, bool) and isinstance(b, (int, float)) and not isinstance(b, bool):
        return abs(a - b) <= 0.005
    return a == b


def score_doc(doc):
    res = run(doc["text"], doc["kind"])
    gold = doc["gold"]
    out = {"id": doc["id"], "kind": doc["kind"], "template": doc["template"]}
    for stage, data, valid in (("first_pass", res["first_pass"]["data"], res["first_pass"]["valid"]),
                               ("final", res["data"], res["status"] == "valid")):
        correct = {k: same(data.get(k), gold[k]) for k in gold}
        out[stage] = {"valid": valid, "correct": correct, "all_correct": all(correct.values())}
    out["repairs"] = len(res["repairs"])
    out["predicted"] = res["data"]
    out["gold"] = gold
    out["errors"] = res["errors"]
    return out


def bootstrap_ci(values, n=2000, seed=7):
    """95% percentile bootstrap interval for the mean of a list of 0/1 values."""
    if not values:
        return [0.0, 0.0]
    rng = random.Random(seed)
    k = len(values)
    means = sorted(sum(values[rng.randrange(k)] for _ in range(k)) / k for _ in range(n))
    return [means[int(0.025 * n)], means[int(0.975 * n) - 1]]


def summarise(scored, stage):
    docs = len(scored)
    valid = [1 if s[stage]["valid"] else 0 for s in scored]
    fields = [1 if v else 0 for s in scored for v in s[stage]["correct"].values()]
    exact = [1 if s[stage]["all_correct"] else 0 for s in scored]
    silent = sum(1 for s in scored if s[stage]["valid"] and not s[stage]["all_correct"])
    valid_n = sum(valid)
    return {
        "documents": docs,
        "schema_pass_rate": valid_n / docs if docs else 0.0,
        "schema_pass_ci95": bootstrap_ci(valid),
        "field_accuracy": sum(fields) / len(fields) if fields else 0.0,
        "field_accuracy_ci95": bootstrap_ci(fields),
        "fields": len(fields),
        "doc_exact_rate": sum(exact) / docs if docs else 0.0,
        "silent_errors": silent,
        "silent_error_rate_among_valid": silent / valid_n if valid_n else 0.0,
        "needs_review": docs - valid_n,
    }


def per_field(scored, stage):
    acc = {}
    for s in scored:
        for k, v in s[stage]["correct"].items():
            acc.setdefault(k, [0, 0])
            acc[k][0] += 1 if v else 0
            acc[k][1] += 1
    return {k: {"correct": c, "total": n, "accuracy": c / n} for k, (c, n) in acc.items()}


def evaluate(docs):
    scored = [score_doc(d) for d in docs]
    report = {"documents": len(docs)}
    for kind in ("invoice", "support_email", "all"):
        sub = [s for s in scored if kind == "all" or s["kind"] == kind]
        report[kind] = {stage: summarise(sub, stage) for stage in ("first_pass", "final")}
        report[kind]["per_field"] = per_field(sub, "final")
        report[kind]["per_field_first_pass"] = per_field(sub, "first_pass")
    report["per_template"] = {}
    for t in sorted(set(s["template"] for s in scored)):
        sub = [s for s in scored if s["template"] == t]
        report["per_template"][t] = {stage: summarise(sub, stage) for stage in ("first_pass", "final")}
    report["repairs_total"] = sum(s["repairs"] for s in scored)
    report["misses"] = [
        {"id": s["id"], "template": s["template"], "status": "valid" if s["final"]["valid"] else "needs_review",
         "wrong": {k: {"predicted": s["predicted"].get(k), "gold": s["gold"][k]} for k, ok in s["final"]["correct"].items() if not ok},
         "errors": s["errors"]}
        for s in scored if not s["final"]["all_correct"]]
    return report
