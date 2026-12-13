#!/usr/bin/env python3
"""Merge the output of a prepare.py labeling run into pipeline/topic_labels.csv.

    assemble.py WORK_DIR [LABELER_NOTE]
    assemble.py WORK_DIR --check

Reads WORK_DIR/chunks/chunk_NNN.jsonl, WORK_DIR/out/labels_NNN.json (one object mapping
each record id to its topic, confidence and runner-up), keymap.json and reuse.csv. Each
label is written once for every Label ID its text stands for. Rows already in
topic_labels.csv are kept as they are. Nothing is written if any record is missing,
labeled twice, unknown or given a topic outside pipeline/topics.py. --check only
reports which chunks are complete.
"""
import glob
import json
import os
import re
import sys

import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "pipeline"))
from topics import TOPICS  # noqa: E402

DEST = os.path.join(HERE, "..", "pipeline", "topic_labels.csv")
IDS = {t[0] for t in TOPICS}
CONF = {"high", "medium", "low"}
COLS = ["id", "board", "agency", "title", "topic", "confidence", "runner_up", "labeler"]


def main():
    work = sys.argv[1]
    check = len(sys.argv) > 2 and sys.argv[2] == "--check"
    note = sys.argv[2] if len(sys.argv) > 2 and not check else "claude-sonnet"
    chunks, records = {}, {}
    for f in sorted(glob.glob(os.path.join(work, "chunks", "chunk_*.jsonl"))):
        n = re.search(r"chunk_(\d+)", f).group(1)
        chunks[n] = [json.loads(line) for line in open(f)]
        for r in chunks[n]:
            records[r["id"]] = r
    labels, problems, notes, done, todo = {}, [], [], [], []
    for n, recs in chunks.items():
        f = os.path.join(work, "out", f"labels_{n}.json")
        if not os.path.exists(f):
            todo.append(n)
            continue
        try:
            x = json.load(open(f))
        except ValueError as e:
            problems.append(f"labels_{n}.json does not parse: {e}")
            todo.append(n)
            continue
        want = {r["id"] for r in recs}
        if set(x) != want:
            problems.append(f"labels_{n}.json: missing {sorted(want - set(x))[:5]}, extra {sorted(set(x) - want)[:5]}")
        for k, v in x.items():
            if k in labels:
                problems.append(f"{k} labeled twice")
            if not isinstance(v, dict) or v.get("topic") not in IDS:
                problems.append(f"{k}: bad topic {v!r}"[:120])
                continue
            if v.get("confidence") not in CONF:
                problems.append(f"{k}: bad confidence {v.get('confidence')!r}")
            ru = v.get("runner_up") or ""
            if ru and ru not in IDS:
                problems.append(f"{k}: bad runner_up {ru!r}")
            if ru == v["topic"]:
                notes.append(k)
                ru = ""
            labels[k] = {"topic": v["topic"], "confidence": v.get("confidence", ""), "runner_up": ru}
        done.append(n)
    if check:
        print(f"{len(done)} of {len(chunks)} chunks labeled; {len(labels)} of {len(records)} records")
        if todo:
            print("chunks still to do: " + " ".join(todo))
        if problems:
            print("problems:\n  " + "\n  ".join(problems[:40]))
        return
    missing = set(records) - set(labels)
    if missing:
        problems.append(f"{len(missing)} records have no label, e.g. {sorted(missing)[:3]}")
    if problems:
        print("NOT WRITTEN -- fix these first:\n  " + "\n  ".join(problems[:40]), file=sys.stderr)
        sys.exit(1)

    keymap = json.load(open(os.path.join(work, "keymap.json")))
    rows = []
    for k, x in labels.items():
        r = records[k]
        for lid in keymap[k]["ids"]:
            rows.append({"id": lid, "board": r["board"], "agency": r["agency"], "title": r["title"], **x, "labeler": note})
    reuse_csv = os.path.join(work, "reuse.csv")
    reused = pd.read_csv(reuse_csv, dtype=str).fillna("") if os.path.exists(reuse_csv) else pd.DataFrame(columns=COLS)
    new = pd.concat([pd.DataFrame(rows, columns=COLS), reused])
    old = pd.read_csv(DEST, dtype=str).fillna("") if os.path.exists(DEST) else pd.DataFrame(columns=COLS)
    new = new[~new["id"].isin(old["id"])].drop_duplicates("id")
    out = pd.concat([old, new])[COLS].sort_values(["board", "title", "id"])
    out.to_csv(DEST, index=False)
    print(f"kept {len(old)} existing labels, added {len(new)} ({len(rows)} from {len(labels)} labeled texts, "
          f"the rest reused) -> {len(out)} in {os.path.normpath(DEST)}"
          + (f"; {len(notes)} runner-ups equal to the topic were cleared" if notes else ""))


if __name__ == "__main__":
    main()
