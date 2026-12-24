#!/usr/bin/env python3
"""Read a board's own committee assignments from its budget request form.

    from_form.py FORM_CSV SHEET_CSV FISCAL_YEAR BOARD

Queens CB2's committees file their budget requests with a Google Form, "Submitting Budget
Requests to Budget Committee". FORM_CSV is its responses, and SHEET_CSV is the year's "CB
FY<YEAR> Requests (all boards, detailed, 2-stage).csv". Each of the board's requests takes the
committee of the response with the same explanation or title, or nearly the same. A request
filed without the form takes the committee that filed most of the form's requests to its agency.
The FY2027 form came before Small Business and Local Economy. A request it gave to Land Use goes
to that committee when committee_labels.csv puts it there (add_small_business.py).

Writes the board's rows of pipeline/form_committees.csv: the year, the request's id, its title
and its committees. The form also names the members who filed it. They are not read or written.
"""
import csv
import difflib
import os
import re
import sys

import pandas as pd

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "pipeline"))
from shared import AGENCY_ABBR, AGENCY_COMMITTEE, EI_KEYWORDS, FORM_COMMITTEES_CSV, load_labels, norm  # noqa: E402

NEW = "Small Business and Local Economy"
FIELDS = {"committee": 2, "agency": 5, "explanation": 6, "title": 13}     # the form's columns


def main():
    form_csv, sheet_csv, fy, board = sys.argv[1:5]
    form = pd.read_csv(form_csv, dtype=str, usecols=list(FIELDS.values())).fillna("")
    form.columns = sorted(FIELDS, key=FIELDS.get)
    by_e, by_t, votes = {}, {}, {}
    for r in form.to_dict("records"):
        c = re.sub(r"\s*committee$", "", r["committee"].strip(), flags=re.I)
        if not c:
            continue
        if norm(r["explanation"]):
            by_e.setdefault(norm(r["explanation"]), c)
        if norm(r["title"]):
            by_t.setdefault(norm(r["title"]), c)
        m = re.search(r"\(([A-Za-z]+)\)", r["agency"])
        if m:
            v = votes.setdefault(m.group(1).upper(), {})
            v[c] = v.get(c, 0) + 1
    usual = {ab: max(v, key=v.get) for ab, v in votes.items()}

    def committees(title, expl, ab):
        ke, kt = norm(expl), norm(title)
        if ke in by_e:
            return [by_e[ke]]
        if kt in by_t:
            return [by_t[kt]]
        for key, known in ((ke, by_e), (kt, by_t)):
            near = difflib.get_close_matches(key, list(known), n=1, cutoff=0.72)
            if near:
                return [known[near[0]]]
        t = f"{title} {expl}".lower()
        if EI_KEYWORDS.search(t):
            return ["Health and Human Services", "Engagement and Inclusion"]
        out = [usual.get(ab) or AGENCY_COMMITTEE.get(ab) or "City Services"]
        if re.search("memorial|monument", t) and "Arts and Culture" not in out:
            out.append("Arts and Culture")
        return out

    d = pd.read_csv(sheet_csv, dtype=str).fillna("")
    d = d[d["Board"] == board]
    rows, labels = [], load_labels()
    for i, t, e, a in zip(d["Label ID"], d["Title"], d["Explanation"], d["Agency"]):
        c = committees(t, e, AGENCY_ABBR.get(a, ""))
        if fy == "2027" and c == ["Land Use"] and labels.get(i, [""])[0] == NEW:
            c = [NEW]
        rows.append({"fiscal_year": fy, "id": i, "title": t, "committees": "|".join(c)})
    old = []
    if os.path.exists(FORM_COMMITTEES_CSV):
        with open(FORM_COMMITTEES_CSV, encoding="utf-8", newline="") as f:
            ids = {r["id"] for r in rows}
            old = [r for r in csv.DictReader(f) if r["fiscal_year"] != fy or r["id"] not in ids]
    with open(FORM_COMMITTEES_CSV, "w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, ["fiscal_year", "id", "title", "committees"], lineterminator="\n")
        w.writeheader()
        w.writerows(old + rows)
    print(f"{len(rows)} {board} FY{fy} requests -> {os.path.normpath(FORM_COMMITTEES_CSV)}")


if __name__ == "__main__":
    main()
