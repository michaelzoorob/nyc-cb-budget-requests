#!/usr/bin/env python3
"""Blind check of a prepare.py labeling run by a second labeler.

    validate.py sample WORK_DIR VAL_DIR [EXCLUDE.json]
    validate.py score WORK_DIR VAL_DIR

sample draws 100 records whose newest year is FY2026 or FY2027 (real titles) and 100
from FY2020-FY2025 (titles are category names), skipping the text keys in EXCLUDE.json
(a list of keys, or a pilot key file whose values carry "text_key"). It writes them
under fresh ids to VAL_DIR/chunks/val_NN.jsonl, for a labeler who reads only rubric.md
and those files, and keeps the answer key in WORK_DIR/val_key.json.

score compares the second labeler's VAL_DIR/out/labels_*.json with the run's labels
(WORK_DIR/out) and with the keyword rules in pipeline/topics.py. The overall figure
weights the two strata by their shares of the run's records. It writes every sampled
record's three topics to validation.csv next to this script.
"""
import csv
import glob
import json
import os
import random
import sys

SEED = 20261214
PER_STRATUM = 100
RECENT = ("2026", "2027")


def records(work):
    out = {}
    for f in sorted(glob.glob(os.path.join(work, "chunks", "chunk_*.jsonl"))):
        for line in open(f):
            r = json.loads(line)
            out[r["id"]] = r
    return out


def labels(folder):
    out = {}
    for f in sorted(glob.glob(os.path.join(folder, "out", "labels_*.json"))):
        x = json.load(open(f))
        items = x.items() if isinstance(x, dict) else ((y["id"], y) for y in x)
        for k, v in items:
            out[k] = v
    return out


def sample(work, val, exclude=None):
    km = json.load(open(os.path.join(work, "keymap.json")))
    recs = records(work)
    skip = set()
    if exclude:
        x = json.load(open(exclude))
        skip = {v["text_key"] for v in x.values()} if isinstance(x, dict) else set(x)
    a = sorted(r for r, v in km.items() if v["year"] in RECENT and v["key"] not in skip)
    b = sorted(r for r, v in km.items() if v["year"] not in RECENT and v["key"] not in skip)
    rng = random.Random(SEED)
    pick = [("A", r) for r in rng.sample(a, PER_STRATUM)] + [("B", r) for r in rng.sample(b, PER_STRATUM)]
    rng.shuffle(pick)
    os.makedirs(os.path.join(val, "chunks"), exist_ok=True)
    os.makedirs(os.path.join(val, "out"), exist_ok=True)
    key = {}
    for n in range(0, len(pick), 50):
        with open(os.path.join(val, "chunks", f"val_{n // 50 + 1:02d}.jsonl"), "w") as f:
            for i, (s, rid) in enumerate(pick[n:n + 50], start=n + 1):
                vid = f"v{i:03d}"
                f.write(json.dumps({**recs[rid], "id": vid}, ensure_ascii=False) + "\n")
                key[vid] = {"rid": rid, "stratum": s, "year": km[rid]["year"], "kw": km[rid]["kw"]}
    json.dump(key, open(os.path.join(work, "val_key.json"), "w"), indent=1)
    print(f"sampled {len(pick)} records ({len(skip)} keys excluded) into {val}/chunks")


def score(work, val):
    km = json.load(open(os.path.join(work, "keymap.json")))
    key = json.load(open(os.path.join(work, "val_key.json")))
    recs, run, second = records(work), labels(work), labels(val)
    share = {"A": sum(v["year"] in RECENT for v in km.values()) / len(km)}
    share["B"] = 1 - share["A"]
    res = {s: {"n": 0, "run": 0, "kw": 0, "hi": 0, "hi_run": 0, "hi_kw": 0, "run_or_ru": 0} for s in "AB"}
    diffs, rows = [], []
    for vid, k in sorted(key.items()):
        o, s = second[vid], run[k["rid"]]
        rec = recs[k["rid"]]
        rows.append({"sample_id": vid, "text_key": km[k["rid"]]["key"], "year": k["year"], "board": rec["board"],
                     "agency": rec["agency"], "title": rec["title"], "second_topic": o["topic"],
                     "second_confidence": o["confidence"], "second_runner_up": o.get("runner_up") or "",
                     "run_topic": s["topic"], "run_confidence": s["confidence"], "keyword_topic": k["kw"]})
        r = res[k["stratum"]]
        r["n"] += 1
        same, kw = s["topic"] == o["topic"], k["kw"] == o["topic"]
        r["run"] += same
        r["kw"] += kw
        r["run_or_ru"] += s["topic"] in (o["topic"], o.get("runner_up"))
        if o["confidence"] == "high":
            r["hi"] += 1
            r["hi_run"] += same
            r["hi_kw"] += kw
        if not same:
            diffs.append(f'{vid} {k["stratum"]} second={o["topic"]}/{o["confidence"]}/{o.get("runner_up") or "-"} '
                         f'run={s["topic"]}/{s["confidence"]} kw={k["kw"]} | {recs[k["rid"]]["title"][:70]}')
    for s in "AB":
        r = res[s]
        print(f'{s} ({"FY2026-27" if s == "A" else "FY2020-25"}): run {r["run"]}/{r["n"]}, keywords {r["kw"]}/{r["n"]}; '
              f'second labeler high confidence {r["hi"]}: run {r["hi_run"]}, keywords {r["hi_kw"]}; '
              f'run matches topic or runner-up {r["run_or_ru"]}/{r["n"]}')
    w = {m: sum(share[s] * res[s][m] / res[s]["n"] for s in "AB") for m in ("run", "kw")}
    print(f'weighted ({share["A"]:.0%} FY2026-27): run {w["run"]:.1%}, keywords {w["kw"]:.1%}')
    print("disagreements:\n  " + "\n  ".join(diffs))
    json.dump({"strata": res, "share": share, "weighted": w, "disagreements": diffs},
              open(os.path.join(work, "val_score.json"), "w"), indent=1)
    out = os.path.join(os.path.dirname(os.path.abspath(__file__)), "validation.csv")
    with open(out, "w", newline="") as f:
        wr = csv.DictWriter(f, fieldnames=list(rows[0]))
        wr.writeheader()
        wr.writerows(rows)
    print(f"wrote {len(rows)} rows to {os.path.normpath(out)}")


if __name__ == "__main__":
    cmd, work, val = sys.argv[1], sys.argv[2], sys.argv[3]
    if cmd == "sample":
        sample(work, val, sys.argv[4] if len(sys.argv) > 4 else None)
    else:
        score(work, val)
