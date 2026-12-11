"""Build the labelled document sets.

    python data/generate.py            # dev set (pool A templates), seed 11
    python data/generate.py holdout    # held-out set (pool B templates, written after the freeze), seed 29
"""
import json
import random
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

SPLITS = {"dev": ("pool_a", 11, 150, 150), "holdout": ("pool_b", 29, 120, 120)}


def build(split):
    pool_name, seed, n_inv, n_em = SPLITS[split]
    pool = __import__(pool_name)
    rng = random.Random(seed)
    rows = []
    for i in range(n_inv):
        tpl = pool.INVOICE_TEMPLATES[i % len(pool.INVOICE_TEMPLATES)]
        text, gold = tpl(rng)
        rows.append({"id": "%s-inv-%03d" % (split, i), "kind": "invoice", "template": tpl.__name__, "text": text, "gold": gold})
    for i in range(n_em):
        tpl = pool.EMAIL_TEMPLATES[i % len(pool.EMAIL_TEMPLATES)]
        text, gold = tpl(rng)
        rows.append({"id": "%s-em-%03d" % (split, i), "kind": "support_email", "template": tpl.__name__, "text": text, "gold": gold})
    return rows


def write(split):
    rows = build(split)
    path = HERE / ("%s.jsonl" % split)
    with open(path, "w", encoding="utf-8", newline="\n") as f:
        for r in rows:
            f.write(json.dumps(r, ensure_ascii=False) + "\n")
    print("wrote", path.name, len(rows), "documents")


if __name__ == "__main__":
    write(sys.argv[1] if len(sys.argv) > 1 else "dev")
