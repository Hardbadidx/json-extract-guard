import json

from common import load

from extractguard.schema import check
import generate


def test_generator_is_deterministic():
    for split in ("dev", "holdout"):
        assert [json.loads(json.dumps(r)) for r in generate.build(split)] == load(split)


def test_every_gold_record_is_schema_valid():
    for split in ("dev", "holdout"):
        for d in load(split):
            assert check(dict(d["gold"]), d["kind"]) == [], d["id"]


def test_split_sizes_and_no_shared_text():
    dev, hold = load("dev"), load("holdout")
    assert len(dev) == 300 and len(hold) == 240
    assert not {d["text"] for d in dev} & {d["text"] for d in hold}
