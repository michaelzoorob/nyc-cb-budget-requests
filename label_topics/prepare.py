#!/usr/bin/env python3
"""Find every request, in any fiscal year, that still needs a topic label, and write one
labeling record per distinct request text.

    prepare.py DATA_DIR WORK_DIR [PER_CHUNK]

DATA_DIR holds the per-year request CSVs and Register files, as for build_stories.py.
A request needs nothing if pipeline/topic_labels.csv already has its Label ID. Otherwise
it reuses the topic of an already-labeled request with the same board and explanation
(boards resubmit heavily). What remains is grouped by board and explanation, as in
label_committees/prepare_years.py, so a request resubmitted in several years is labeled
once, from its newest year.

Writes WORK_DIR/chunks/chunk_NNN.jsonl (PER_CHUNK records each, default 50), keymap.json
(record id -> the Label IDs it stands for, its year and the keyword rules' topic) and
reuse.csv. assemble.py turns the labelers' output into rows of pipeline/topic_labels.csv.
"""
import glob
import hashlib
import json
import math
import os
import sys

import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "pipeline"))
from shared import YEARS, norm, request_id  # noqa: E402
from topics import topic_of  # noqa: E402

LABELS = os.path.join(HERE, "..", "pipeline", "topic_labels.csv")
MIN_EXPL = 30   # shorter explanations ("see attached") are too generic to match on
CAP = 1500      # characters of explanation shown to the labelers


def text_key(board, title, expl):
    """Requests sharing this key are the same request text and get one label."""
    e = norm(expl)
    k = f"E|{board}|{e}" if len(e) >= MIN_EXPL else f"R|{request_id(board, title, expl)}"
    return hashlib.sha1(k.encode()).hexdigest()[:12]


def load_year(data, fy):
    """One year's requests with the DCP category from the Register, as build_stories.requests."""
    d = pd.read_csv(os.path.join(data, f"CB FY{fy} Requests (all boards, detailed, 2-stage).csv"), dtype=str).fillna("")
    reg = os.path.join(data, f"Register_FY{fy}_allboards.csv")
    if os.path.exists(reg):
        r = pd.read_csv(reg, dtype=str).fillna("")
        r = r[r.publication == sorted(r.publication.unique())[0]].drop_duplicates("tracking_code")
        d = d.merge(r[["tracking_code", "request"]], left_on="Tracking Code", right_on="tracking_code", how="left").fillna("")
    else:
        d["request"] = ""
    return d


def load_labels():
    if not os.path.exists(LABELS):
        return {}
    d = pd.read_csv(LABELS, dtype=str).fillna("")
    return {r["id"]: r for r in d.to_dict("records")}


def main():
    data, work = sys.argv[1], sys.argv[2]
    per = int(sys.argv[3]) if len(sys.argv) > 3 else 50
    labels = load_labels()
    years = [fy for fy in YEARS if os.path.exists(os.path.join(data, f"CB FY{fy} Requests (all boards, detailed, 2-stage).csv"))]
    frames = {fy: load_year(data, fy) for fy in years}          # YEARS runs newest first

    by_expl = {}                                                # (board, explanation) -> a labeled row
    for fy, d in frames.items():
        for b, e, i in zip(d.Board, d.Explanation, d["Label ID"]):
            k = (b, norm(e))
            if len(k[1]) >= MIN_EXPL and k not in by_expl and i in labels:
                by_expl[k] = labels[i]

    reuse, records, keymap, seen = [], {}, {}, set()
    for fy, d in frames.items():
        for r in d.to_dict("records"):
            lid = r["Label ID"]
            if lid in labels or lid in seen:
                continue
            seen.add(lid)
            hit = by_expl.get((r["Board"], norm(r["Explanation"])))
            if hit is not None:
                reuse.append({"id": lid, "board": r["Board"], "agency": r["Agency"], "title": r["Title"],
                              "topic": hit["topic"], "confidence": hit["confidence"], "runner_up": hit["runner_up"],
                              "labeler": "reused: same board and explanation as a labeled request"})
                continue
            k = text_key(r["Board"], r["Title"], r["Explanation"])
            if k not in records:
                e = r["Explanation"]
                records[k] = {"board": r["Board"], "agency": r["Agency"], "type": r["Type"], "category": r["request"],
                              "title": r["Title"], "explanation": e if len(e) <= CAP else e[:CAP] + " [...]"}
                kw = topic_of(r["request"] or r["Title"], r["Agency"], r["Type"], r["Title"], e)
                keymap[k] = {"year": fy, "kw": kw, "ids": []}
            keymap[k]["ids"].append(lid)

    os.makedirs(os.path.join(work, "chunks"), exist_ok=True)
    os.makedirs(os.path.join(work, "out"), exist_ok=True)
    for f in glob.glob(os.path.join(work, "chunks", "chunk_*.jsonl")):
        os.remove(f)
    keys = sorted(records, key=lambda k: (records[k]["board"], k))
    width = len(str(len(keys)))
    out_map = {}
    for n, k in enumerate(keys, start=1):
        rid = f"t{n:0{width}d}"
        records[k] = {"id": rid, **records[k]}
        out_map[rid] = {"key": k, **keymap[k]}
    n_chunks = math.ceil(len(keys) / per) if keys else 0
    for c in range(n_chunks):
        with open(os.path.join(work, "chunks", f"chunk_{c + 1:03d}.jsonl"), "w") as f:
            for k in keys[c * per:(c + 1) * per]:
                f.write(json.dumps(records[k], ensure_ascii=False) + "\n")
    json.dump(out_map, open(os.path.join(work, "keymap.json"), "w"))
    pd.DataFrame(reuse, columns=["id", "board", "agency", "title", "topic", "confidence", "runner_up", "labeler"]) \
        .to_csv(os.path.join(work, "reuse.csv"), index=False)
    n_ids = sum(len(v["ids"]) for v in out_map.values())
    print(f"{sum(len(d) for d in frames.values())} requests in {len(frames)} years; {len(labels)} Label IDs already labeled; "
          f"reused {len(reuse)}; {len(keys)} distinct texts to label (covering {n_ids} Label IDs) in {n_chunks} chunks of <= {per}")


if __name__ == "__main__":
    main()
