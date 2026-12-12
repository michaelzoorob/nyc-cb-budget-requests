#!/usr/bin/env python3
"""Pull the written sections out of DCP's Statements of Community District Needs
(FY2026 and later layout): the board's overview, its top three pressing issues with the
text it wrote for each, and for each of the seven policy areas the most important issue
it picked plus its "Needs for ..." paragraphs.

    parse_narratives.py OUT.json PDF [PDF ...]

The layout is driven by fonts. Body text is the most common Inter-Regular size; DCP's
issue picks and the "Needs for" subheadings are bold at body size; section, area and
request-table headings are matched by their fixed texts. Page numbers are kept so the
page can cite the PDF page.
"""
import collections
import json
import os
import re
import sys

import fitz

AREAS = ["HEALTHCARE AND HUMAN SERVICES", "YOUTH, EDUCATION AND CHILD WELFARE",
         "PUBLIC SAFETY AND EMERGENCY SERVICES", "CORE INFRASTRUCTURE, CITY SERVICES AND RESILIENCY",
         "HOUSING, ECONOMIC DEVELOPMENT AND LAND USE", "TRANSPORTATION AND MOBILITY",
         "PARKS, CULTURAL AND OTHER COMMUNITY FACILITIES"]
def norm_area(s):
    """'Healthcare and Human Services' -> 'HEALTHCARE AND HUMAN SERVICES' (or None)."""
    k = re.sub(r"[^A-Z]", "", s.upper())
    for a in AREAS:
        if re.sub(r"[^A-Z]", "", a) == k:
            return a
    return None


SEC = re.compile(r"^(\d)\.\s+[A-Z0-9 ,&]+$")


def lines_of(doc):
    """Yield (page, kind, text, block) for every text line, where kind is one of
    sec / area / table / bold / body / skip."""
    # Body size: the size of DCP's own fixed body lines ("Most Important Issue Related
    # to ..."). The most common size can be the request tables' smaller type when a board
    # wrote little prose.
    sizes, fixed = collections.Counter(), collections.Counter()
    for page in doc:
        for b in page.get_text("dict")["blocks"]:
            for l in b.get("lines", []):
                for s in l["spans"]:
                    if s["text"].strip() and s["font"] == "Inter-Regular":
                        sizes[round(s["size"], 1)] += len(s["text"])
                        if s["text"].strip().startswith(("Most Important Issue Related to", "The three most pressing")):
                            fixed[round(s["size"], 1)] += 1
    big = [(n, z) for z, n in sizes.items() if z >= 10]
    body = fixed.most_common(1)[0][0] if fixed else (max(big)[1] if big else 11.5)
    out = []
    for pno, page in enumerate(doc):
        for bi, b in enumerate(page.get_text("dict")["blocks"]):
            for l in b.get("lines", []):
                sp = [s for s in l["spans"] if s["text"].strip()]
                if not sp:
                    continue
                s = sp[0]
                text = " ".join("".join(x["text"] for x in l["spans"]).split())
                font, size = s["font"], s["size"]
                if not font.startswith("Inter"):
                    kind = "skip"                       # census tables, page numbers
                elif (SEC.match(text) or text == "REQUESTS") and "Medium" in font and size > body + 2:
                    kind = "sec"                        # a numbered caps line in a board's prose is not one
                elif text in AREAS:
                    kind = "area"
                elif text in ("CAPITAL BUDGET REQUESTS", "EXPENSE BUDGET REQUESTS"):
                    kind = "table"
                elif abs(size - body) > 0.35:
                    kind = "skip"                       # running header (board name), tables
                elif "Bold" in font:
                    kind = "bold"
                else:
                    kind = "body"
                out.append((pno + 1, kind, text, (pno, bi)))
    return out


def join(parts):
    """Join wrapped lines into paragraphs (a new PyMuPDF block starts a paragraph)."""
    paras, cur, last = [], [], None
    for text, blk in parts:
        if last is not None and blk != last and cur:
            paras.append(cur)
            cur = []
        cur.append(text)
        last = blk
    if cur:
        paras.append(cur)
    res = []
    for p in paras:
        s = ""
        for t in p:
            if s.endswith("-") and not s.endswith(" -") and t[:1].islower():
                s = s[:-1] + t                         # hyphen at a line wrap
            else:
                s = (s + " " + t) if s else t
        res.append(s.strip())
    return [p for p in res if p]


def parse(path):
    doc = fitz.open(path)
    L = lines_of(doc)
    rec = {"overview": [], "top3": [], "areas": {}}
    sec, area, mode, cur = None, None, None, None
    buf = []                                           # (text, block) for the current piece

    def flush():
        nonlocal buf, cur
        if cur is not None and buf:
            cur["text"] = cur.get("text", []) + join(buf)
        buf = []

    for page, kind, text, blk in L:
        if kind == "sec":
            flush()
            m = SEC.match(text)
            if m:
                sec, area, mode, cur = int(m.group(1)), None, None, None
                if sec == 3:
                    cur = {"page": page}
                    rec["overview_obj"] = cur
            continue
        if sec == 3 and kind == "body":
            buf.append((text, blk))
            continue
        if sec == 4:
            if kind == "body" and text.startswith("The three most pressing issues facing"):
                continue
            if kind == "bold" and cur is not None and not buf and cur["issue"].count("(") > cur["issue"].count(")"):
                cur["issue"] += " " + text             # a pick that wrapped onto a second line
                continue
            if kind == "bold":
                # A board's own heading that repeats the issue name (any case) is not a new issue.
                if cur is not None and not buf and cur["issue"].lower() == text.lower():
                    continue
                if cur is not None and not buf and not cur.get("text"):
                    # Two bold lines in a row: DCP listed the picks first (QN02 style);
                    # keep listing them and match the texts to them later.
                    pass
                flush()
                cur = {"issue": text, "page": page}
                rec["top3"].append(cur)
                continue
            if kind == "body" and cur is not None:
                buf.append((text, blk))
            continue
        if sec == 5:
            if kind == "area":
                flush()
                area = text
                rec["areas"].setdefault(area, {"issue": [], "issue_page": page, "issue_text": [], "needs": []})
                mode, cur = None, None
                continue
            if kind == "table":
                flush()
                mode, cur = "table", None
                continue
            if kind == "body" and text.startswith("Most Important Issue Related to"):
                key = norm_area(text[len("Most Important Issue Related to"):])
                if key:
                    flush()
                    area = key
                    rec["areas"].setdefault(area, {"issue": [], "issue_page": page, "issue_text": [], "needs": []})
                    mode = None
            if area is None or mode == "table":
                continue
            A = rec["areas"][area]
            if kind == "body" and text.startswith("Most Important Issue Related to"):
                flush()
                mode, cur = "mi", {"_": 1}
                A["_mi"] = cur
                continue
            if kind == "body" and text.startswith("Community District Needs Related to"):
                flush()
                mode, cur = "needs", None
                continue
            if mode == "mi":
                if kind == "bold" and not buf:
                    if A["issue"] and A["issue"][-1].count("(") > A["issue"][-1].count(")"):
                        A["issue"][-1] += " " + text   # a pick that wrapped onto a second line
                    else:
                        A["issue"].append(text)
                    continue
                if kind in ("body", "bold"):
                    buf.append((text, blk))
                continue
            if mode == "needs":
                if kind == "bold":
                    if A["needs"] and A["needs"][-1]["heading"] == text and not buf:
                        continue                      # DCP repeats the subheading
                    flush()
                    cur = {"heading": text, "page": page}
                    A["needs"].append(cur)
                    continue
                if kind == "body":
                    if cur is None:
                        cur = {"heading": "", "page": page}
                        A["needs"].append(cur)
                    buf.append((text, blk))
            continue
    flush()
    ov = rec.pop("overview_obj", None)
    rec["overview"] = ov.get("text", []) if ov else []
    rec["overview_page"] = ov["page"] if ov else None
    for a in rec["areas"].values():
        mi = a.pop("_mi", None)
        a["issue_text"] = mi.get("text", []) if mi else []
    # QN02 style: the picks are listed first and each is followed by its own heading and
    # text, which leaves empty entries; drop the empty duplicates.
    t3 = rec["top3"]
    if any(not x.get("text") for x in t3):
        names = [x["issue"].lower() for x in t3]
        rec["top3"] = [x for i, x in enumerate(t3) if x.get("text") or names.count(x["issue"].lower()) == 1]
    merged = {}
    for x in rec["top3"]:
        k = x["issue"].lower()
        if k.startswith("other - write in"):
            k = (k, len(merged))                       # several write-ins are several issues
        if k in merged:
            merged[k]["text"] = merged[k].get("text", []) + x.get("text", [])
        else:
            merged[k] = x
    rec["top3"] = list(merged.values())
    if not rec["top3"]:
        # A board that replaced DCP's form with its own pages ("Priority 1: ..."): read
        # from the section heading to section 5 and keep each priority as a write-in.
        pages, on = [], False
        for pno, page in enumerate(doc):
            t = page.get_text()
            if "TOP THREE PRESSING ISSUES OVERALL" in t and "most pressing" not in t.lower()[:0] and not on:
                on = "TABLE OF CONTENTS" not in t
            if on:
                if "SUMMARY OF COMMUNITY DISTRICT NEEDS AND BUDGET" in t and pages:
                    break
                pages.append((pno + 1, t))
        txt = "\n".join(f"\f{pno}\n{t}" for pno, t in pages)
        parts = re.split(r"^(Priority \d: .+)$", txt, flags=re.M)
        for i in range(1, len(parts) - 1, 2):
            pg = re.findall(r"\f(\d+)", "".join(parts[:i]))
            body = re.sub(r"\f\d+\n", "", parts[i + 1])
            paras = [" ".join(x.split()) for x in re.split(r"\n\s*\n", body) if len(x.split()) > 3]
            name = parts[i].split(":", 1)[1].strip()
            if re.search(r"(\band|&|,)$", name) and paras:           # a title that wrapped
                first, _, rest = paras[0].partition(" ")
                name, paras[0] = f"{name} {first}", rest
            rec["top3"].append({"issue": "Other - Write In (Required)", "write_in": name,
                                "page": int(pg[-1]) if pg else None, "text": paras})
    for x in rec["top3"]:
        x.setdefault("text", [])
    return rec


if __name__ == "__main__":
    out = {}
    for p in sys.argv[2:]:
        m = re.search(r"FY(\d{4})_([A-Z]{2}\d{2})", os.path.basename(p))
        try:
            out[f"{m.group(1)}_{m.group(2)}"] = parse(p)
        except Exception as e:                       # report and keep going
            print("FAIL", p, e, file=sys.stderr)
    json.dump(out, open(sys.argv[1], "w"), indent=1, ensure_ascii=False)
    print(f"parsed {len(out)} statements", file=sys.stderr)
