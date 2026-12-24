#!/usr/bin/env python3
"""Build stories/search/, the text behind the stories page's phrase trends: what each
board wrote in its Statement of Community District Needs, FY2008 on, and the
explanations of its budget requests, FY2020 on.

    build_ngram.py [DATA_DIR] [OUT_DIR]

stories_search.py describes the files.

Statements: the board's own narrative only, so that years compare. FY2008-FY2025 text
comes from DATA_DIR/statement_text/FY<year>_<code>.txt (fetch_statement_text.py). From
FY2017 DCP's format adds request tables after each policy area and request lists after
section 6; both are cut. Lines that appear in four or more boards' Statements in a year
are DCP's template (headings, census tables, menu items) and are dropped, as are running
headers (a line on three or more pages of one Statement). FY2026 on come from
narratives.json, which already holds only what the board wrote.

Requests: explanations only (titles before FY2026 are DCP's category names), cut at 800
characters because the Register caps earlier years there, without the "Location: ..."
prefix FY2026 on adds.

Boards repeat much of their text from year to year, so each distinct sentence is stored
once per board with the years it appears in (a bit mask over the Statement years).
"""
import collections
import json
import unicodedata
import os
import re
import sys

import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from shared import YEARS  # noqa: E402
from stories_search import write_search  # noqa: E402

DATA = sys.argv[1] if len(sys.argv) > 1 else os.path.expanduser("~/Downloads")
OUT = sys.argv[2] if len(sys.argv) > 2 else os.path.join(HERE, "..", "stories", "search")
NARR = json.load(open(os.path.join(HERE, "narratives.json")))
PARSED = sorted({int(k[:4]) for k in NARR})                       # years read from narratives.json
S_YEARS = list(range(2008, max(PARSED) + 1))
R_YEARS = sorted(int(y) for y in YEARS)
BORO = [("M", "MN"), ("BX", "BX"), ("BK", "BK"), ("Q", "QN"), ("SI", "SI")]
MAXCB = {"MN": 12, "BX": 12, "BK": 18, "QN": 14, "SI": 3}
BOARDS = [f"{pre}CB{n}" for pre, pdf in BORO for n in range(1, MAXCB[pdf] + 1)]
PDFCODE = {f"{pre}CB{n}": f"{pdf}{n:02d}" for pre, pdf in BORO for n in range(1, MAXCB[pdf] + 1)}
BIDX = {b: i for i, b in enumerate(BOARDS)}
SENT = re.compile(r"(?<=[.!?])[\"”’)]*\s+(?=[\"“(]?[A-Z0-9])")
LOCATION = re.compile(r"^\s*Location:\s*.+? - .+? & .+?\b(?:Street|St|Avenue|Ave|Road|Rd|Place|Pl|Boulevard|Blvd|Parkway|Pkwy|"
                      r"Drive|Dr|Lane|Ln|Terrace|Ter|Court|Ct|Way|Expressway|Expy|Highway|Hwy|Square|Sq|Plaza|Loop|Walk|"
                      r"Bridge|Turnpike|Concourse|Broadway|Esplanade)\.?\s+")


def normalize(text):
    """Ligature characters (FY2021-22 store "traffic" as "tra\ufb03c") and odd hyphens."""
    text = unicodedata.normalize("NFKC", text)
    text = re.sub("[\u2010\u2011\u2012]", "-", text).replace("\u00ad", "").replace("\u200b", "")
    return re.sub("\\s*[\u2013\u2014]\\s*", " - ", text)


# Some fonts drop a ligature as a space ("transporta on", "tra c"); FY2021's lose nearly
# every "ti". A pair is rejoined when the ligature makes a word the other years use
# far more often than the first piece on its own.
LIGS = ("ti", "tti", "tt", "ffi", "fi", "ff", "fl", "ffl")
VOCAB = collections.Counter()


def repair(text):
    def join(m):
        a, b = m.group(1), m.group(2)                      # b is only looked at, not consumed
        al = a.lower()
        for lig in LIGS:
            w = VOCAB[al + lig + b.lower()]
            # The joined word must be far more common than the first piece alone (other
            # years have a few broken pieces too); a single letter is never a word here.
            if w >= 3 and (len(al) == 1 or w >= 20 * VOCAB[al]):
                return a + lig
        return a + " "
    damaged = len(re.findall(r"\b[a-z]{3,}a on\b", text)) >= 10     # judged before any repair
    text = re.sub(r"\b([A-Za-z]+) (?=([a-z]+)\b)", join, text)
    if not damaged:
        return text
    # A Statement whose font dropped "ti" inside words also dropped it at word edges
    # ("at the same me", "Ci Bike"). Only in such a Statement: put it back where the
    # longer word is far more common in other years than the piece left.
    def start(m):
        x = m.group(2)
        w = VOCAB["ti" + x.lower()]
        return m.group(1) + ("ti" if w >= 20 and w >= 3 * VOCAB[x.lower()] else "") + x
    def end(m):
        x = m.group(1)
        w = VOCAB[x.lower() + "ti"]
        return x + ("ti" if w >= 20 and w >= 20 * VOCAB[x.lower()] else "")
    text = re.sub(r"(^|[\s(\"'])([a-z]{2,})\b", start, text)
    return re.sub(r"\b([A-Za-z]+)\b(?=[ -])", end, text)


def key(line):
    return re.sub(r"\s+", " ", re.sub(r"\d+", "#", line.lower())).strip(" .,:;-•*·")


TABLE = re.compile(r"^((Capital|Expense) (Budget )?Requests related to|Priority\s+Agency\b|The Community Board submitted the following budget requests)", re.I)
HEADING = re.compile(r"^(\d+(\.\d+)*\.\s+[A-Z]|(Main|Most Important) Issues? Related to|Community District Needs (and Requests )?Related to)", re.I)
AREA = {"health care and human services", "healthcare and human services", "youth, education and child welfare",
        "public safety and emergency services", "core infrastructure, city services and resiliency",
        "housing, economic development and land use", "transportation", "transportation and mobility",
        "parks, cultural and other community facilities"}
STOP = re.compile(r"^\d\.\s+(Other Budget Requests|Summary of Prioriti?\s?zed Budget Requests|Summary Tables of All Prioriti?\s?zed Budget Requests)$", re.I)


def statement_lines(text):
    """(page, line) for the narrative part of one Statement's layout text: request
    tables are cut, and so is everything from the request lists at the end."""
    out, skip, stops = [], False, collections.Counter()
    for pno, page in enumerate(text.split("\f"), 1):
        for raw in page.split("\n"):
            s = " ".join(raw.split())
            if not s:
                out.append((pno, ""))
                continue
            m = STOP.match(s)
            if m:
                stops[m.group(1).lower()] += 1
                # The contents list names the section first, in title case; the body
                # heading is the second appearance or is set in capitals.
                if s.isupper() or stops[m.group(1).lower()] >= 2:
                    return out
                continue
            if TABLE.match(s):
                skip = True
                continue
            if skip:
                caps = re.match(r"^[A-Z][A-Z ,&/'-]{10,}$", s) and len(s.split()) >= 3
                if caps or HEADING.match(s) or s.lower() in AREA:
                    skip = False
                else:
                    continue
            out.append((pno, s))
    return out


def paragraphs(lines):
    """Join wrapped lines into paragraphs (a blank line ends one)."""
    paras, cur = [], ""
    for _, s in lines + [(0, "")]:
        if not s:
            if cur:
                paras.append(cur)
            cur = ""
            continue
        if cur.endswith("-") and not cur.endswith(" -") and s[:1].islower():
            cur = cur[:-1] + s                                     # a word split at the line end
        else:
            cur = (cur + " " + s) if cur else s
    return paras


URL = re.compile(r"(https?://|www\.)\S+", re.I)


def sentences(paras):
    out = []
    for p in paras:
        p = URL.sub(" ", p)
        for s in SENT.split(p):
            s = s.strip()
            if len(s.split()) >= 3:
                out.append(s)
    return out


# ---- Statements ---------------------------------------------------------------------
docs = {}                                                   # (year, board) -> list of sentences
txt_dir = os.path.join(DATA, "statement_text")
for fy in S_YEARS:
    if fy == 2021 or fy in PARSED:
        continue
    for b in BOARDS:
        path = os.path.join(txt_dir, f"FY{fy}_{PDFCODE[b]}.txt")
        if os.path.exists(path):
            VOCAB.update(w.lower() for w in re.findall(r"[A-Za-z]+", normalize(open(path, errors="replace").read())))
for fy in S_YEARS:
    if fy in PARSED:
        continue
    per = {}
    for b in BOARDS:
        path = os.path.join(txt_dir, f"FY{fy}_{PDFCODE[b]}.txt")
        if os.path.exists(path) and os.path.getsize(path):
            per[b] = statement_lines(repair(normalize(open(path, errors="replace").read())))
    if not per:
        continue
    seen = collections.Counter()
    for b, lines in per.items():
        seen.update({key(s) for _, s in lines if s})
    for b, lines in per.items():
        within = collections.Counter(key(s) for _, s in lines if s)
        pages = collections.defaultdict(set)
        for p, s in lines:
            if s:
                pages[key(s)].add(p)
        kept = [(p, s) for p, s in lines if not s or (seen[key(s)] < 4 and len(pages[key(s)]) < 3 and len(key(s)) > 1)]
        docs[(fy, b)] = sentences(paragraphs(kept))
for k, r in NARR.items():
    fy, b = int(k[:4]), None
    code = k[5:]
    for bb, c in PDFCODE.items():
        if c == code:
            b = bb
    if b is None:
        continue
    paras = list(r["overview"])
    for x in r["top3"]:
        paras += x["text"]
    for a in r["areas"].values():
        paras += a["issue_text"]
        for n in a["needs"]:
            paras += n.get("text", [])
    docs[(fy, b)] = sentences(paras)

S, index = [], {}
filed = [[] for _ in S_YEARS]
words = [{} for _ in S_YEARS]
for (fy, b), sents in sorted(docs.items()):
    yi = S_YEARS.index(fy)
    if not sents:
        continue
    filed[yi].append(BIDX[b])
    words[yi][BIDX[b]] = sum(len(s.split()) for s in sents)
    for s in dict.fromkeys(sents):                          # a sentence counts once per Statement
        k = (BIDX[b], re.sub(r"\W+", " ", s.lower()).strip())
        if k in index:
            S[index[k]][1] |= 1 << yi
        else:
            index[k] = len(S)
            S.append([BIDX[b], 1 << yi, s])

# ---- Requests -----------------------------------------------------------------------
R, rindex = [], {}
nreq = [{} for _ in R_YEARS]
for fy in R_YEARS:
    path = os.path.join(DATA, f"CB FY{fy} Requests (all boards, detailed, 2-stage).csv")
    if not os.path.exists(path):
        continue
    d = pd.read_csv(path, dtype=str).fillna("")
    yi = R_YEARS.index(fy)
    for b, e in zip(d.Board, d.Explanation):
        if b not in BIDX:
            continue
        nreq[yi][BIDX[b]] = nreq[yi].get(BIDX[b], 0) + 1
        t = LOCATION.sub("", " ".join(e.split()))[:800].strip()
        if not t:
            continue
        k = (BIDX[b], re.sub(r"\W+", " ", t.lower()).strip())
        if k in rindex:
            R[rindex[k]][1].append(yi)
        else:
            rindex[k] = len(R)
            R.append([BIDX[b], [yi], t])

out = {"boards": BOARDS, "sy": S_YEARS, "ry": R_YEARS, "parsedFrom": min(PARSED), "filed": filed, "words": words,
       "nreq": nreq, "S": S, "R": R}
write_search(OUT, out)
per_year = {fy: len(filed[i]) for i, fy in enumerate(S_YEARS)}
print(f"wrote {OUT}: {len(S)} distinct Statement sentences, {len(R)} distinct request texts; "
      f"Statements per year {per_year}", file=sys.stderr)
