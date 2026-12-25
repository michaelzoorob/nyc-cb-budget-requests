#!/usr/bin/env python3
"""Build stories/: a page that reads across community boards. For the whole city, a
borough, a council district or one board it says which issues the boards called most
pressing in their Statements of Community District Needs, what they asked the City to
fund (by topic, see topics.py), how agencies answered, and quotes the boards' own words.
Each request's topic comes from topic_labels.csv (see label_topics/); a request without
a label falls back to the rules in topics.py, and the build log counts those.

    build_stories.py [DATA_DIR] [OUT_DIR]

DATA_DIR holds the per-year request CSVs and Register files (default ~/Downloads).
OUT_DIR defaults to stories/ in the repo. Writes index.html, trends.json (topic counts
for every year, FY2020 on) and, for the years with parsed Statements, fy<YEAR>.json (each
request's topic, answer and title, and the issues each board named) and fy<YEAR>-text.json
(the requests' explanations and responses, and each board's written sections from
narratives.json). The page shows its numbers from the first while the second loads.
build_ngram.py writes the rest, stories/search-*.json.
"""
import csv
import json
import os
import re
import sys

import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from shared import NO_REQUESTS, YEARS, LATEST, page_meta, report_script  # noqa: E402
from topics import AREAS, TOPICS, topic_of  # noqa: E402

DATA = sys.argv[1] if len(sys.argv) > 1 else os.path.expanduser("~/Downloads")
OUT = sys.argv[2] if len(sys.argv) > 2 else os.path.join(HERE, "..", "stories")
NARR = json.load(open(os.path.join(HERE, "narratives.json")))
STORY_YEARS = sorted({k[:4] for k in NARR}, reverse=True)          # years with Statements parsed
YEAR_URL = {y: ("/dashboard/" if y == LATEST else f"/fy{y}/") for y in YEARS}
PDF_URL = "https://github.com/NYCPlanning/labs-cd-needs-statements/blob/master/{pre}%20DNS%20FY%20{fy}/FY{fy}_Statement_{code}.pdf"
BORO = [("M", "Manhattan", "MN"), ("BX", "Bronx", "BX"), ("BK", "Brooklyn", "BK"), ("Q", "Queens", "QN"), ("SI", "Staten Island", "SI")]
SIX = [("can", r"^agency supports and can accommodate"), ("cannot", r"^agency supports but cannot accommodate"),
       ("completed", r"^this request has already been completed"), ("alternative", r"^agency does not support but can address"),
       ("unclear", r"^the agency does not understand"), ("oppose", r"^agency does not support")]
ANSWERS = [k for k, _ in SIX] + ["none", "other"]
AREA_NAMES = ["HEALTHCARE AND HUMAN SERVICES", "YOUTH, EDUCATION AND CHILD WELFARE", "PUBLIC SAFETY AND EMERGENCY SERVICES",
              "CORE INFRASTRUCTURE, CITY SERVICES AND RESILIENCY", "HOUSING, ECONOMIC DEVELOPMENT AND LAND USE",
              "TRANSPORTATION AND MOBILITY", "PARKS, CULTURAL AND OTHER COMMUNITY FACILITIES"]
# The Statements' seven areas in topics.py's order (same areas, DCP's names).
AREA_KEY = dict(zip(AREA_NAMES, ["hhs", "yec", "pse", "inf", "hed", "trn", "prk"]))
# A top-three issue covers several topics; the per-area picks line up with one (TOPICS).
TOP3_TOPICS = {
    "affordable housing": ["housing"], "parks and open space": ["newparks", "parkfix", "parkcare", "parkprog", "trees"],
    "crime and public safety": ["police", "cameras", "prevent"], "schools": ["seats", "schoolfix", "schoolprog"],
    "traffic": ["trafficsafety", "congestion", "trafficenf"], "infrastructure resiliency": ["coastal", "flooding"],
    "trash removal and cleanliness": ["sanitation"], "land use trends": ["landuse"], "homelessness": ["homeless"],
    "street conditions (roadway maintenance)": ["streets"], "street flooding": ["flooding"], "senior services": ["seniors"],
    "health care services": ["health"], "transit (buses & subways)": ["subways", "buses", "access"],
    "social services": ["lowinc"], "economic recovery and development": ["business"], "unemployment": ["jobs"],
    "police-community relations": ["prevent"], "emergency and disaster response": ["fire"],
    "youth and children's services": ["afterschool"],
}


def answer(text):
    t = " ".join(str(text).split()).lower()
    if not t:
        return "none"
    for key, rx in SIX:
        if re.match(rx, t):
            return key
    return "other"


def board_code(pdf_code):
    """'QN02' -> 'QCB2'."""
    pre = {b[2]: b[0] for b in BORO}[pdf_code[:2]]
    return f"{pre}CB{int(pdf_code[2:])}"


def topic_labels():
    """{Label ID: topic} from topic_labels.csv, keeping only topics that topics.py defines."""
    path = os.path.join(HERE, "topic_labels.csv")
    if not os.path.exists(path):
        return {}
    d = pd.read_csv(path, dtype=str).fillna("")
    ok = {t[0] for t in TOPICS}
    return {i: t for i, t in zip(d["id"], d["topic"]) if t in ok}


LABELED = topic_labels()
FELL_BACK = {}      # year -> requests that took the keyword rules' topic


def requests(fy):
    """One year's requests with their DCP category (from the Register) and topic."""
    d = pd.read_csv(os.path.join(DATA, f"CB FY{fy} Requests (all boards, detailed, 2-stage).csv"), dtype=str).fillna("")
    reg = os.path.join(DATA, f"Register_FY{fy}_allboards.csv")
    if os.path.exists(reg):
        r = pd.read_csv(reg, dtype=str).fillna("")
        r = r[r.publication == sorted(r.publication.unique())[0]].drop_duplicates("tracking_code")
        d = d.merge(r[["tracking_code", "request"]], left_on="Tracking Code", right_on="tracking_code", how="left").fillna("")
    else:
        d["request"] = ""
    rule = [topic_of(c or t, a, ty, t, e) for c, a, ty, t, e in zip(d.request, d.Agency, d.Type, d.Title, d.Explanation)]
    d["topic"] = [LABELED.get(i, r) for i, r in zip(d["Label ID"], rule)]
    FELL_BACK[fy] = sum(i not in LABELED for i in d["Label ID"])
    first = int(min(YEARS))
    ys = d["History Years"].map(lambda h: sorted({int(y) for y in str(h).split("|") if y.strip().isdigit() and int(y) <= int(fy)} | {int(fy)}))
    d["years"] = ys.map(len)
    # Every year since the first, leaving out a board's years with no published requests.
    d["every"] = [y == [n for n in range(first, int(fy) + 1) if str(n) not in NO_REQUESTS.get(b, [])]
                  for y, b in zip(ys, d["Board"])]
    return d


# Boards: names, borough, DCP area names (from the planner), council districts.
planner = json.load(open(os.path.join(HERE, "..", "plan", "planner.json")))["boards"]
boards = []
for pre, boro, pdfpre in BORO:
    codes = sorted((c for c in planner if re.match(rf"^{pre}CB\d+$", c)), key=lambda c: int(c[len(pre) + 2:]))
    for c in codes:
        n = int(c[len(pre) + 2:])
        boards.append({"code": c, "name": f"{boro} CB{n}", "boro": pre, "area": planner[c].get("areaName", ""),
                       "pdf": {fy: PDF_URL.format(pre=pdfpre, fy=fy, code=f"{pdfpre}{n:02d}") for fy in STORY_YEARS}})
BIDX = {b["code"]: i for i, b in enumerate(boards)}
council = {}
with open(os.path.join(HERE, "contacts", "council_members.csv")) as f:
    for row in csv.DictReader(f):
        council[row["council_district"]] = row["name"]
cds = {}
with open(os.path.join(HERE, "contacts", "board_council_districts.csv")) as f:
    for row in csv.DictReader(f):
        if float(row["share"]) >= 0.10 and row["board"] in BIDX:   # at least a tenth of the board's area
            cds.setdefault(row["council_district"], []).append([BIDX[row["board"]], round(float(row["share"]), 2)])
cds = {k: {"name": council.get(k, ""), "boards": sorted(v, key=lambda x: -x[1])} for k, v in sorted(cds.items(), key=lambda x: int(x[0]))}

TIDX = {t[0]: i for i, t in enumerate(TOPICS)}
os.makedirs(OUT, exist_ok=True)

# Every year's topic counts by board, for the trend lines and the rising/falling leads.
trends = {}
for fy in sorted(YEARS):
    path = os.path.join(DATA, f"CB FY{fy} Requests (all boards, detailed, 2-stage).csv")
    if not os.path.exists(path):
        raise SystemExit(f"no requests for FY{fy} in {DATA}; the trends would lose that year")
    d = requests(fy)
    t = {}
    for (b, top), g in d.groupby(["Board", "topic"]):
        if b in BIDX:
            t.setdefault(str(BIDX[b]), {})[str(TIDX[top])] = len(g)
    trends[fy] = {"boards": sorted({BIDX[b] for b in d.Board if b in BIDX}), "n": t}
json.dump(trends, open(os.path.join(OUT, "trends.json"), "w"), separators=(",", ":"))

# Issues the boards picked, across the years with Statements (names as DCP prints them).
ISSUES, PICKS = [], []
for k, r in NARR.items():
    for x in r["top3"]:
        if x["issue"] not in ISSUES:
            ISSUES.append(x["issue"])
    for a, v in r["areas"].items():
        for i in v["issue"]:
            if [a, i] not in PICKS and a in AREA_KEY:
                PICKS.append([a, i])
ISSUES.sort()
PICKS.sort(key=lambda p: (AREA_NAMES.index(p[0]), p[1]))
issue_topics = {}
for t in TOPICS:
    for name in t[3]:
        issue_topics.setdefault(name.lower(), []).append(t[0])

for fy in STORY_YEARS:
    d = requests(fy)
    agencies = sorted(a for a in d.Agency.unique() if a)
    AG = {a: i for i, a in enumerate(agencies)}
    reqs, texts = [], []
    for bd, top, ty, resp, yrs, ev, ag, ti, ex, lid in zip(d.Board, d.topic, d.Type, d["Agency Response"], d.years, d.every,
                                                         d.Agency, d.Title, d.Explanation, d["Label ID"]):
        if bd not in BIDX:
            continue
        reqs.append([BIDX[bd], TIDX[top], 1 if ty == "Capital" else 0, ANSWERS.index(answer(resp)), int(yrs), 1 if ev else 0,
                     AG.get(ag, -1), ti])
        texts.append([" ".join(ex.split()), " ".join(resp.split()), lid])
    narr = {}
    for k, r in NARR.items():
        if not k.startswith(fy):
            continue
        b = BIDX.get(board_code(k[5:]))
        if b is None:
            continue
        narr[b] = {"ov": r["overview"], "ovp": r.get("overview_page"),
                   "top3": [{"i": ISSUES.index(x["issue"]), "w": x.get("write_in", ""), "t": x["text"], "p": x.get("page")} for x in r["top3"]],
                   "areas": [{"a": AREA_NAMES.index(a), "i": [PICKS.index([a, i]) for i in v["issue"] if [a, i] in PICKS],
                              "t": v["issue_text"], "p": v.get("issue_page"),
                              "n": [{"h": n["heading"], "t": n.get("text", []), "p": n.get("page")} for n in v["needs"]]}
                             for a, v in r["areas"].items() if a in AREA_NAMES]}
    named = {b: {"top3": [{k: v for k, v in x.items() if k != "t"} for x in n["top3"]],
                 "areas": [{"a": a["a"], "i": a["i"]} for a in n["areas"]]} for b, n in narr.items()}
    for name, x in ((f"fy{fy}.json", {"fy": fy, "agencies": agencies, "requests": reqs, "narr": named}),
                    (f"fy{fy}-text.json", {"requests": texts, "narr": narr})):
        with open(os.path.join(OUT, name), "w", encoding="utf-8") as f:
            json.dump(x, f, ensure_ascii=False, separators=(",", ":"))

META = {
    "years": STORY_YEARS, "allYears": sorted(trends), "latest": STORY_YEARS[0], "yearUrl": YEAR_URL,
    "boros": [[b[0], b[1]] for b in BORO], "boards": [{k: b[k] for k in ("code", "name", "boro", "area", "pdf")} for b in boards],
    "cds": cds, "areas": [[k, v] for k, v in AREAS], "areaDcp": [AREA_KEY[a] for a in AREA_NAMES],
    "topics": [[t[0], t[1], t[2]] for t in TOPICS], "answers": ANSWERS,
    "issues": [[i, [TIDX[t] for t in (TOP3_TOPICS.get(i.lower()) or [])]] for i in ISSUES],
    "picks": [[AREA_NAMES.index(a), i, [TIDX[t] for t in issue_topics.get(i.lower(), [])]] for a, i in PICKS],
}
page = open(os.path.join(HERE, "stories_page.html"), encoding="utf-8").read()
META_TAGS = page_meta("What community boards say and ask for",
                      "The issues NYC community boards call most pressing, what they ask the City for and how agencies "
                      "answer, for the city, a borough, a council district or one board.")
with open(os.path.join(OUT, "index.html"), "w", encoding="utf-8") as f:
    f.write(page.replace("__HEAD_META__", META_TAGS).replace("__REPORT__", report_script()).replace("__META__", json.dumps(META, ensure_ascii=False, separators=(",", ":"))))
sizes = {fn: os.path.getsize(os.path.join(OUT, fn)) // 1024 for fn in sorted(os.listdir(OUT)) if not fn.startswith("search")}
print("wrote", os.path.normpath(OUT), sizes, file=sys.stderr)
fell = {fy: n for fy, n in sorted(FELL_BACK.items()) if n}
print(f"topics: {len(LABELED)} labeled Label IDs; requests on the keyword rules instead: {fell or 'none'}", file=sys.stderr)
