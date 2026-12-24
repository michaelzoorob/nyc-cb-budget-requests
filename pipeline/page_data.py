#!/usr/bin/env python3
"""How a dashboard page carries its requests (the JSON in #cbData), written and read back.

    page_data.py DATA_DIR

writes each year's request CSV to DATA_DIR from the pages in the repo. With them the summary
and stories pages rebuild from the repo alone, and generate_cb2_html.py --from-page rebuilds
the dashboard pages. update.sh runs all of it with FROM_PAGES=1.

A page's text has lost the source's stray control characters (generate_cb2_html.py's
clean_text), so a CSV written here is not the original one to the byte. Every page built
from it is.
"""
import json
import os
import re
import sys

# The fields each row carries besides its cells: JSON name -> CSV column. In the JSON their
# names start with a period.
ATTRS = {"tc": "Tracking Code", "fp": "Follow-up Purpose", "fc": "Follow-up Contact", "fu": "Follow-up URL",
         "fa": "Follow-up Agency", "why": "Follow-up Why", "id": "Label ID", "hy": "History Years",
         "pr": "Prior Response", "cd": "Location Districts", "cw": "Location Match", "loc": "Location",
         "committees": "Committees", "board": "Board",
         "rd": "Letter Request", "ad": "Letter Response", "od": "Letter OMB"}
# OMB's two answers take three fields, because most repeat: "OMB Response" is the Adopted answer,
# or the Executive one where the Register has no Adopted one. ".oe" is the Executive answer, "="
# where it is the same text. ".os" is shared.omb_shown(), which of them the page shows.
OMB_FIELDS = ("OMB Response", ".oe", ".os")
# The page's own name for a column whose CSV name is longer.
LABEL = {"Agency Stance (MZ added)": "Agency Stance"}


def newlines(t):
    return re.sub(r"\r\n?", "\n", t)


def packed(values):
    """A column as the page stores it: its distinct values and each row's index into them, or
    the values themselves when few repeat."""
    vals = [newlines(v) for v in values]
    distinct = list(dict.fromkeys(vals))
    if len(distinct) > 0.8 * len(vals):
        return vals
    at = {v: i for i, v in enumerate(distinct)}
    return {"d": distinct, "i": [at[v] for v in vals]}


def omb_columns(executive, adopted):
    """OMB_FIELDS' columns from the two answers."""
    from shared import omb_shown
    executive, adopted = [list(map(newlines, x)) for x in (executive, adopted)]
    shown = [omb_shown(e, a) for e, a in zip(executive, adopted)]
    return {"OMB Response": [a if s else e for e, a, s in zip(executive, adopted, shown)],
            ".oe": ["=" if s and e == a else e if s else "" for e, a, s in zip(executive, adopted, shown)],
            ".os": shown}


def omb_answers(main, oe, os_):
    """The Executive and Adopted answers back from OMB_FIELDS' columns."""
    return ([m if not s or e == "=" else e for m, e, s in zip(main, oe, os_)],
            [m if s else "" for m, s in zip(main, os_)])


def script_json(x):
    """JSON that can sit in a <script>: no "</script>" or "<!--" can end it early."""
    return json.dumps(x, ensure_ascii=False, separators=(",", ":")).replace("<", "\\u003c")


def rows_from_page(path):
    """A built page's requests as the table its CSV would give."""
    import pandas as pd
    with open(path, encoding="utf-8") as f:
        data = json.loads(re.search(r'<script type="application/json" id="cbData">(.*?)</script>', f.read(), re.S).group(1))
    col = {k: v if isinstance(v, list) else [v["d"][i] for i in v["i"]] for k, v in data["c"].items()}
    col["OMB Executive Response"], col["OMB Adopted Response"] = omb_answers(*(col.pop(k) for k in OMB_FIELDS))
    names = {**{"." + k: c for k, c in ATTRS.items()}, **{v: k for k, v in LABEL.items()}}
    d = pd.DataFrame({names.get(k, k): v for k, v in col.items()}, dtype=str)
    for c in ATTRS.values():            # a field no row of the year uses is left out of the page
        if c not in d:
            d[c] = ""
    return d


def page_path(fy):
    from shared import LATEST
    return os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "dashboard" if fy == LATEST else f"fy{fy}", "index.html")


if __name__ == "__main__":
    from shared import YEARS
    os.makedirs(sys.argv[1], exist_ok=True)
    for fy in YEARS:
        out = os.path.join(sys.argv[1], f"CB FY{fy} Requests (all boards, detailed, 2-stage).csv")
        d = rows_from_page(page_path(fy))
        d.to_csv(out, index=False)
        print(f"FY{fy}: {len(d)} requests -> {out}", file=sys.stderr)
