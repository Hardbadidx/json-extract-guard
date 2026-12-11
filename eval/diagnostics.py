"""Break the recorded results down: what the repair loop changed, and why each held-out miss happened.

    python eval/diagnostics.py      # writes eval/diagnostics.json
"""
import collections
import json

from common import ROOT, dump, load

from extractguard import run
from extractguard.evaluate import same


def analyse(split):
    out = {"repairs_by_reason": collections.Counter(), "by_template": {}, "examples": []}
    rescued_ok = rescued_wrong = broke = 0
    wrong_fields = collections.Counter()
    for d in load(split):
        r = run(d["text"], d["kind"])
        for x in r["repairs"]:
            out["repairs_by_reason"][x["field"] + ": " + x["why"]] += 1
        first_ok = all(same(r["first_pass"]["data"].get(k), v) for k, v in d["gold"].items())
        final_ok = all(same(r["data"].get(k), v) for k, v in d["gold"].items())
        if not r["first_pass"]["valid"] and r["status"] == "valid":
            if final_ok:
                rescued_ok += 1
            else:
                rescued_wrong += 1
        if first_ok and not final_ok:
            broke += 1
        t = out["by_template"].setdefault(d["template"], collections.Counter())
        for k, v in d["gold"].items():
            if not same(r["data"].get(k), v):
                wrong_fields[(d["template"], k)] += 1
                t[k] += 1
                if sum(1 for e in out["examples"] if e["template"] == d["template"] and e["field"] == k) < 1:
                    out["examples"].append({"id": d["id"], "template": d["template"], "field": k, "predicted": r["data"].get(k),
                                            "gold": v, "status": r["status"]})
    out["repairs_by_reason"] = dict(out["repairs_by_reason"].most_common())
    out["by_template"] = {k: dict(v) for k, v in out["by_template"].items()}
    out["loop"] = {"invalid_then_valid_and_fully_correct": rescued_ok, "invalid_then_valid_but_wrong": rescued_wrong,
                   "correct_first_pass_broken_by_repair": broke}
    return out


if __name__ == "__main__":
    res = {"dev": analyse("dev"), "holdout": analyse("holdout")}
    dump(res, ROOT / "eval" / "diagnostics.json")
    print(json.dumps({s: {"loop": res[s]["loop"], "by_template": res[s]["by_template"]} for s in res}, indent=1))
    for e in res["holdout"]["examples"]:
        print(e)
    print(json.dumps(res["holdout"]["repairs_by_reason"], indent=1))
