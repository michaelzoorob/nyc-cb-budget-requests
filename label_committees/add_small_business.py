#!/usr/bin/env python3
"""Move business and local-economy requests to Small Business and Local Economy.

Queens CB2 added the committee in 2026, after its FY2027 form was filed. rubric.md now
defines it. This script applies it to the existing labels without relabeling everything.

    add_small_business.py prepare WORK_DIR [N_CHUNKS]
    add_small_business.py apply WORK_DIR

prepare: reads every year's requests from the dashboard pages and keeps those that could
belong to the committee: addressed to SBS, EDC or DCWP, labeled Land Use with a business
topic in their text, or with one in their title. It groups them by board and explanation as
prepare_years.py does, and writes WORK_DIR/chunks/chunk_NN.jsonl and keymap.json. Each
labeler reads rubric.md, answers for each record whether Small Business and Local Economy
is its primary committee, and writes WORK_DIR/out/answers_NN.json as
[{"id": ..., "small_business": true or false}, ...].

apply: checks that every record has exactly one true/false answer, then gives each "true"
request's labels the committee as their primary in pipeline/committee_labels.csv. A second
committee is kept. Nothing is written if an answer is missing, duplicated or unknown.
Queens CB2's own FY2027 requests follow through from_form.py's rule, in form_committees.csv.
"""
import csv
import glob
import json
import math
import os
import re
import sys

import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "pipeline"))
sys.path.insert(0, HERE)
from page_data import page_path, rows_from_page  # noqa: E402
from prepare_years import text_key  # noqa: E402
from shared import FORM_COMMITTEES_CSV, LABELS_CSV, YEARS  # noqa: E402

COMMITTEE = "Small Business and Local Economy"
AGENCIES = {"Small Business Services", "Economic Development Corporation", "Dept. of Consumer & Worker Protection"}
TOPIC = re.compile(
    r"small[- ]business|small,? (?:local|independent) business|local business|\bBIDs?\b|business improvement|merchants?\b|"
    r"storefront|(?:commercial|retail|business|shopping) (?:corridor|strip|district|area|street|avenue|vitality|"
    r"revitali[sz]|vacanc|rent|tenant|lease|hub|center)|local econom|"
    r"economic (?:develop|revitali[sz]|growth|recovery|opportunit)|"
    r"job (?:creation|training|placement|development|opportunit|growth|fair|center)|workforce|entrepreneur|vendors?\b|"
    r"vending|industrial (?:business|zone|area|park|sector|job)|manufactur|\bIBZs?\b|night ?life|restaurants?\b|tourism|"
    r"M/?WBE|minority[- ]owned|\bmakers\b|(?:farmers?|public|night|holiday|street|indoor) market|commercial revitali|"
    r"business owners?|businesses", re.I)
NOTE = "moved to " + COMMITTEE + ", 2026-12-24"


def prepare(work, n_chunks):
    records, keymap = {}, {}
    for fy in YEARS:                      # newest first, so a record shows its latest wording
        d = rows_from_page(page_path(fy))
        for _, r in d.iterrows():
            land = r.Committees.split("|")[0] == "Land Use"
            if not (r.Agency in AGENCIES or TOPIC.search(r.Title) or (land and TOPIC.search(r.Explanation))):
                continue
            k = text_key(r.Board, r.Title, r.Explanation)
            keymap.setdefault(k, set()).add(r["Label ID"])
            records.setdefault(k, {"id": k, "board": r.Board, "agency": r.Agency, "type": r.Type,
                                   "title": r.Title, "explanation": r.Explanation})
    os.makedirs(f"{work}/chunks", exist_ok=True)
    recs = sorted(records.values(), key=lambda r: (r["agency"], r["title"], r["board"], r["id"]))
    size = math.ceil(len(recs) / n_chunks)
    for i in range(n_chunks):
        with open(f"{work}/chunks/chunk_{i:02d}.jsonl", "w") as f:
            for r in recs[i * size:(i + 1) * size]:
                f.write(json.dumps(r) + "\n")
    with open(f"{work}/keymap.json", "w") as f:
        json.dump({k: sorted(v) for k, v in keymap.items()}, f)
    print(f"{len(recs)} distinct request texts (covering {len(set().union(*keymap.values()))} label ids) "
          f"in chunks of <= {size}")


def apply(work):
    with open(f"{work}/keymap.json") as f:
        keymap = json.load(f)
    answers, problems = {}, []
    for path in sorted(glob.glob(f"{work}/out/answers_*.json")):
        with open(path) as f:
            for x in json.load(f):
                k = x.get("id")
                if k in answers:
                    problems.append(f"duplicate id {k} ({os.path.basename(path)})")
                if k not in keymap:
                    problems.append(f"unknown id {k} ({os.path.basename(path)})")
                if not isinstance(x.get("small_business"), bool):
                    problems.append(f"{k}: small_business is not true or false")
                answers[k] = x.get("small_business")
    missing = set(keymap) - set(answers)
    if missing:
        problems.append(f"{len(missing)} records have no answer, e.g. {sorted(missing)[:3]}")
    if problems:
        sys.exit("NOT WRITTEN -- fix these first:\n  " + "\n  ".join(problems[:40]))
    move = {i for k, yes in answers.items() if yes for i in keymap[k]}
    lab = pd.read_csv(LABELS_CSV, dtype=str).fillna("")
    hit = lab["id"].isin(move) & (lab["primary"] != COMMITTEE)
    was = lab.loc[hit, "primary"].value_counts().to_dict()
    lab.loc[hit, "secondary"] = lab.loc[hit, "secondary"].where(lab.loc[hit, "secondary"] != COMMITTEE, "")
    lab.loc[hit, "primary"] = COMMITTEE
    lab.loc[hit, "labeler"] = lab.loc[hit, "labeler"] + "; " + NOTE
    lab.to_csv(LABELS_CSV, index=False)
    with open(FORM_COMMITTEES_CSV, encoding="utf-8", newline="") as f:
        form = list(csv.DictReader(f))
    print(f"{sum(answers.values())} of {len(answers)} request texts belong to {COMMITTEE}; {int(hit.sum())} labels moved, "
          f"from {was}")
    print("On the form as Land Use:", [r["title"] for r in form if r["id"] in move and r["committees"] == "Land Use"])


if __name__ == "__main__":
    if sys.argv[1:2] == ["prepare"]:
        prepare(sys.argv[2], int(sys.argv[3]) if len(sys.argv) > 3 else 6)
    elif sys.argv[1:2] == ["apply"]:
        apply(sys.argv[2])
    else:
        sys.exit(__doc__)
