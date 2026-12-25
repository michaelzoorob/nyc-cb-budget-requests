#!/usr/bin/env python3
"""Render one fiscal year's two-stage detailed spreadsheet as a single self-contained
HTML page. Each request shows the agency's response and OMB's, from the Adopted Budget and,
where it differs, the Executive Budget.
Click a column name to sort; click its funnel button to filter. The summary cards and
a row's type, board, agency, stance and follow-up are buttons that filter the table to
that value, and clicking one again removes the filter.

    generate_cb2_html.py [--fy YEAR] [CSV] [OUT]
    generate_cb2_html.py [--fy YEAR] --from-page [PAGE] [OUT]

The page carries its requests as JSON and draws the rows near the screen. Its script and
styles are in page/: table.js (the table, filters and search), letters.js (follow-up
letters), letter_panel.html and dashboard.css. All of them are written into the page, so
it stays one file. --from-page takes the requests from a page already built (default the
committed one) instead of a CSV, to rebuild it after a change to page/, the letter
descriptions or facts, or the contacts, without the data directory.

A Year menu links the pages for every year in shared.YEARS. The latest year is the
site root (/); earlier years live at /fy<YEAR>/. Filters carry across years, so a
board, committee, search or column filter set on one year's page stays set on the
next. The URL records all of it, which makes any view shareable."""
import html
import json
import os
import re
import sys
import pandas as pd

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from page_data import ATTRS, LABEL, omb_columns, packed, rows_from_page, script_json  # noqa: E402
from shared import (FOLLOWUP_COLS, LATEST, PDF_YEARS, PUBLICATIONS, YEARS,  # noqa: E402
                    NO_REQUESTS, SCHOOL_CAPACITY, canonical_body, page_meta, report_script, load_form_committees, load_labels,
                    load_letter_descriptions, load_letter_facts, omb_latest,
                    request_text, site_key, text_key)

argv = sys.argv[1:]
FY = LATEST
if "--fy" in argv:
    _i = argv.index("--fy")
    FY = argv[_i + 1]
    del argv[_i:_i + 2]
FROM_PAGE = "--from-page" in argv
if FROM_PAGE:
    argv.remove("--from-page")
CSV = argv[0] if len(argv) > 0 else f"CB FY{FY} Requests (all boards, detailed, 2-stage).csv"
OUT = argv[1] if len(argv) > 1 else f"CB2 FY{FY} Requests and Agency Responses.html"
HERE = os.path.dirname(os.path.abspath(__file__))
if FROM_PAGE:
    PAGE = argv[0] if len(argv) > 0 else os.path.join(HERE, "..", "dashboard" if FY == LATEST else f"fy{FY}", "index.html")
    OUT = argv[1] if len(argv) > 1 else PAGE
FROM_PDF = FY in PDF_YEARS
YEAR_URL = {y: ("/dashboard/" if y == LATEST else f"/fy{y}/") for y in YEARS}
MONTHS = ["January", "February", "March", "April", "May", "June", "July", "August",
          "September", "October", "November", "December"]


def pub_month(pub):                       # "20240116" -> "January 2024"
    return f"{MONTHS[int(pub[4:6]) - 1]} {pub[:4]}"


REG_URL = "https://data.cityofnewyork.us/City-Government/Register-of-Community-Board-Budget-Requests/vn4m-mk4t"
REPO_URL = "https://github.com/NYCPlanning/labs-cd-needs-statements"

BORO_FULL = {"M": "Manhattan", "BX": "Bronx", "BK": "Brooklyn", "Q": "Queens", "SI": "Staten Island"}
DCP2 = {"M": "MN", "BX": "BX", "BK": "BK", "Q": "QN", "SI": "SI"}
BORO_ORDER = {"M": 0, "BX": 1, "BK": 2, "Q": 3, "SI": 4}
MAXCB = {"M": 12, "BX": 12, "BK": 18, "Q": 14, "SI": 3}
# Every board, including ones absent from this year, so a board carried over from
# another year's page can still be named ("Brooklyn CB6 has no FY2020 requests").
ALL_BOARDS = [f"{b}CB{n}" for b in BORO_ORDER for n in range(1, MAXCB[b] + 1)]


def _split(b):
    m = re.match(r"([A-Z]+)CB(\d+)", str(b))
    return m.group(1), m.group(2)


def board_short(b):                       # "QCB2" -> "Queens CB2"
    a, n = _split(b)
    return f"{BORO_FULL[a]} CB{n}"


def board_full_name(b):                   # "QCB2" -> "Queens Community Board 2"
    a, n = _split(b)
    return f"{BORO_FULL[a]} Community Board {n}"


def board_pdf_url(b):                     # opens in GitHub's viewer instead of downloading
    a, n = _split(b)
    return f"{REPO_URL}/blob/master/{DCP2[a]}%20DNS%20FY%20{FY}/FY{FY}_Statement_{DCP2[a]}{n.zfill(2)}.pdf"


def _bk(b):
    a, n = _split(b)
    return (BORO_ORDER.get(a, 9), int(n))


df = rows_from_page(PAGE) if FROM_PAGE else pd.read_csv(CSV, dtype=str).fillna("")
if FROM_PAGE:       # committee labels changed since the page was built
    _lab = {**load_labels(), **load_form_committees(FY)}
    df["Committees"] = ["|".join(_lab.get(i) or [c]) for i, c in zip(df["Label ID"], df["Committees"])]
for _c in FOLLOWUP_COLS + ["Tracking Code", "Label ID", "History Years", "Prior Response",
                           "Location Districts", "Location Match", "Location"]:   # older CSVs lack some of these
    if _c not in df:
        df[_c] = ""
# The letters describe a request and its responses in plain words (label_letters/). A
# request from before FY2026, whose title is only DCP's category, is described by the
# board's own first sentence when that sentence starts with what the board asked for.
LETTER = load_letter_descriptions()
if "Follow-up Agency" in df:                    # a page's data may predate a change in the names
    df["Follow-up Agency"] = [canonical_body(a) if a else "" for a in df["Follow-up Agency"]]
_ASK_VERB = re.compile(r"(?i)^(provide|fund|build|construct|reconstruct|install|repair|replace|renovate|upgrade|restore|"
                       r"create|establish|expand|increase|hire|add|allocate|conduct|study|develop|improve|maintain|"
                       r"support|continue|extend|implement|design|acquire|purchase|assign|enhance|rehabilitate|"
                       r"resurface|repave|plant|clean|remove|convert|open|keep|train|complete|reduce|ensure|update|"
                       r"modernize|redesign|investigate|evaluate|assess|reinstate|retain|preserve|protect|enforce|"
                       r"dredge|demolish|relocate|reopen|rebuild|widen|fix|address|resume|prevent|prohibit|expedite)\b")
_STREET = [(r"\bBlvd\b\.?", "Boulevard"), (r"\bPkwy\b\.?", "Parkway"), (r"\bExpwy\b\.?|\bExpy\b\.?", "Expressway"),
           (r"\b(\d+(?:st|nd|rd|th)|[A-Z][a-z]+) Ave\b\.?", r"\1 Avenue"), (r"\b(\d+(?:st|nd|rd|th)) St\b\.?", r"\1 Street"),
           (r"\b(in|within|throughout|across) (?:the )?(?:CB|CD|Community Board|Community District) ?\d+(?: district| area)?\b", r"\1 our district")]


_ABBR = re.compile(r"^(?:\(?[A-Z]\.|(?:[A-Za-z]\.){2,}|(?:St|Ave|Dept|No|Nos|Mr|Ms|Mrs|Dr|Inc|Co|Corp|Jr|Sr|vs|approx"
                   r"|Blvd|Rd|Pl|Pkwy|Bldg|Fl|Rm|Ste|Div|Mt|Ft|bet|btw|btwn|Sq|Gov|incl)\.)$")
_PREFIX = re.compile(r"(?i)^(?:requests?\s*[:\-–]\s*|please\s+)")


def _sentences(s):
    """A text's sentences, without breaking at "St." or "U.S." (as the page script splits them)."""
    out, start = [], 0
    for m in re.finditer(r"[.!?]+(?=\s|$)", s):
        words = s[start:m.end()].split()
        if m.end() < len(s) and words and _ABBR.match(words[-1]):
            continue
        out.append(s[start:m.end()].strip())
        start = m.end()
    if s[start:].strip():
        out.append(s[start:].strip())
    return out


_RUN_ON = re.compile(r"[a-z0-9.,)]\s+(?:Due|The|This|These|There|It|We|Our|Currently|Also|Additionally|Please)\s")


def rule_request(expl):
    """'Provide funding to social adult day services programs.' -> 'provide funding to social
    adult day services programs', for the letter's 'asked the agency to ...'. Its first sentence
    (after a "Request:" label), when that sentence starts with what the board asked for and is
    short enough to keep whole. A later sentence could need the first to make sense, so the
    letter quotes those instead."""
    real = [x for x in _sentences(" ".join(clean_text(expl).split())) if re.search(r"[A-Za-z]{3}", x)]
    first = _PREFIX.sub("", re.sub(r"\s*\(Previous Tracking No[^)]*\)", "", real[0] if real else "")).rstrip(" .!?;,")
    if not _ASK_VERB.match(first):
        return ""
    # Text that would read badly as the letter's own words is quoted instead: all capitals,
    # two sentences run together without a period, or a sentence cut inside a parenthesis.
    letters = [ch for ch in first if ch.isalpha()]
    if (len(letters) > 10 and sum(ch.isupper() for ch in letters) > 0.6 * len(letters) or first.split()[0].isupper()
            or _RUN_ON.search(first) or first.count("(") != first.count(")") or "Explanation:" in first):
        return ""
    for a, b in _STREET:
        first = re.sub(a, b, first)
    first = first[0].lower() + first[1:]
    if len(first) > 220:          # too long to paraphrase whole: the letter quotes it instead
        return ""
    return first


def _ws(v):
    return " ".join(str(v).split())


boards = sorted(df["Board"].unique(), key=_bk)
board_name = {b: board_short(b) for b in ALL_BOARDS}
board_full = {b: board_full_name(b) for b in ALL_BOARDS}
board_pdf = {b: board_pdf_url(b) for b in boards}

_chk, _cur = [], None
for _b in boards:
    _ab = _split(_b)[0]
    if _ab != _cur:
        _cur = _ab
        _chk.append(f'<div class="cm-grp">{html.escape(BORO_FULL[_ab])}</div>')
    _ck = " checked"                      # the page opens on every board; ?board= narrows it
    _chk.append(f'<label class="cm-opt" data-name="{html.escape(board_name[_b] + " " + _b)}">'
                f'<input type="checkbox" value="{html.escape(_b)}"{_ck}> {html.escape(board_name[_b])}</label>')
board_checklist = "".join(_chk)

# Years Requested counts the budget years, through this one, in which the board made the
# request. FY2020 is the site's first year, so its page has nothing earlier to count.
SHOW_YEARS = FY != min(YEARS)
DISPLAY = (["Priority", "Type", "Board", "Agency", "Title", "Explanation"] + (["Years Requested"] if SHOW_YEARS else [])
           + ["Agency Response", "OMB Response", "Agency Stance (MZ added)", "Follow-up"])
WIDE = {"Title", "Explanation", "Agency Response", "OMB Response"}
PCT = {"Priority": 6, "Type": 6, "Board": 5, "Agency": 8, "Title": 12,
       "Explanation": 13, "Agency Response": 16.5, "OMB Response": 16.5,
       "Agency Stance (MZ added)": 7.5, "Follow-up": 9.5}
if SHOW_YEARS:                      # room for Years Requested, from the three long texts
    PCT.update({"Explanation": 12, "Agency Response": 13.5, "OMB Response": 13.5, "Years Requested": 7})
# Each column's filter kind is fixed, so a filter means the same thing on every year's
# page. (Choosing by the number of distinct values made Priority a checkbox list on
# FY2027 and a "contains" text box on earlier years.)
# Agency was a "contains" text box until the Agency cells became clickable. readURL()
# still reads an old link's text ("?c_agency=parks") as every agency that contains it.
FILTER_KIND = {"Priority": "set", "Type": "set", "Board": "set", "Agency": "set", "Agency Stance": "set",
               "Follow-up": "set", "Years Requested": "set"}
FOLLOWUPS = ["Contact agency", "Contact elected officials", "Contact agency and elected officials",
             "Track with agency", "Use 311 or another channel", "No follow-up needed"]

# Some years' Statement PDFs could not be used for a few boards, which then come
# from the Register. The page says which.
YEAR_NOTE = {
    "2025": (" The Register has no FY2025 requests from Brooklyn CB6, CB12 or CB16. Brooklyn CB16's "
             "Statement lists its requests, so they appear here. No agency or OMB response to them was "
             "published. DCP published no FY2025 Statement for Brooklyn CB6 or CB12, so those boards are absent."),
    "2020": (" The Register has no FY2020 requests from Brooklyn CB6, and DCP published no FY2020 Statement "
             "for it, so the board is absent."),
    "2026": (" The FY2026 Bronx PDFs list each request without the agency's response, so the Bronx "
             "boards' responses come from the Register. The Register has no FY2026 requests from Bronx CB12, "
             "so its 11 requests appear without responses. DCP's FY2026 file for Manhattan CB7 holds CB6's "
             "requests, so Manhattan CB7 comes entirely from the Register."),
}
MIXED = " A few boards come from the Register instead. See the note above." if FROM_PDF and FY in YEAR_NOTE else ""

n_omb_all = (df["OMB Executive Response"].str.strip() != "").sum()
_num = df[df["Priority"].str.isdigit()].assign(_p=lambda x: x["Priority"].astype(int))


def _ranked_within(keys):
    """Share of groups whose priorities run exactly 1..n."""
    g = _num.groupby(keys)["_p"].apply(lambda s: sorted(s) == list(range(1, len(s) + 1)))
    return g.mean() if len(g) else 0


# FY2027 Statements rank a board's requests to each agency separately.
BY_AGENCY = _ranked_within(["Board", "Type", "Agency"]) > 0.9 and _ranked_within(["Board", "Type"]) < 0.5
_ex, _ad = PUBLICATIONS[FY][1:]
_OMB_TIP = (f"OMB's answer in the Adopted Budget ({pub_month(_ad)}). Where its answer in the Executive Budget "
            f"({pub_month(_ex)}) said something else, the cell shows both. To see only those requests, "
            "filter this column for \"Adopted Budget:\".") if _ad else (
            f"OMB's answer in the Executive Budget ({pub_month(_ex)}). Its answer in the Adopted Budget comes in June.")
if FROM_PDF:
    TOOLTIP = {
        "Priority": (f"The request's priority number in the board's FY{FY} Statement of Community District Needs (PDF)."
                     + (f" In FY{FY} a board ranks its requests to each agency separately. Priority 2 is the board's "
                        "second capital or expense request to that agency, so several requests share each number. "
                        "These priorities are not comparable with other years." if BY_AGENCY else "")),
        "Type": "Capital or Expense, from the Statement PDF's capital and expense sections.",
        "Board": "Borough + community board (e.g. QCB2 = Queens Community Board 2).",
        "Agency": "The city agency responsible for the request (from the Statement PDF).",
        "Title": ("The request's title in the Statement PDF. Where a board wrote no title of its own, "
                  "this is DCP's standard request category." + MIXED),
        "Explanation": "The board's description and justification of the request (from the Statement PDF).",
        "Agency Response": f"The agency's full written response, from the FY{FY} Statement of Community District Needs (PDF)." + MIXED,
        "OMB Response": _OMB_TIP + " From NYC Open Data's Register of Community Board Budget Requests, matched to each request "
                        f"by its text ({100 * n_omb_all / max(1, len(df)):.1f}% of requests matched).",
    }
else:
    _ag = PUBLICATIONS[FY][0]
    TOOLTIP = {
        "Priority": "The board's priority for this request (from NYC Open Data's Register of Community Board Budget Requests).",
        "Type": "Capital or Expense, from the request's tracking code in the Register.",
        "Board": "Borough + community board (e.g. QCB2 = Queens Community Board 2).",
        "Agency": "The city agency responsible for the request (from the Register).",
        "Title": "DCP's standard category for the request (from the Register). Boards' own titles begin in FY2026.",
        "Explanation": "The board's description and justification of the request (from the Register).",
        "Agency Response": f"The agency's response, from the Register's {pub_month(_ag)} round of agency responses.",
        "OMB Response": _OMB_TIP + " From the Register.",
    }
TOOLTIP["Years Requested"] = (
    f"How many budget years from FY{min(YEARS)} through FY{FY} the board made this request. A request counts as the "
    "same one when its explanation begins with the same words, so a reworded request starts over. The site's data "
    f"begin in FY{min(YEARS)}, so a request made every year may be older.")
TOOLTIP["Agency Stance (MZ added)"] = (
    "Added by MZ. Support, Oppose or Neutral/Unclear, read from the first sentence of the agency response. "
    "It records whether the agency supports the request, regardless of whether it can fund it."
    + ("" if FROM_PDF else
       " Before FY2026 agencies mostly answered with standard phrases that take no position, such as "
       "\"Further study by the agency of this request is needed\", so most requests read Neutral/Unclear."))

TOOLTIP["Follow-up"] = (
    "The next step for a board that still wants this request, read from the agency and OMB responses by a model "
    "following label_followup/rubric.md in the repository. Draft letter writes a follow-up letter to the agency, "
    "the district's Council Members or the Borough President.")

committees_list = sorted({c for cs in df["Committees"] for c in str(cs).split("|") if c})


def clean_text(v):
    """Display-only cleanup of artifacts in the source text. The Register's \\x1a stands
    for an apostrophe ("the City\\x1as vision"), U+FFFD marks a character lost upstream
    (usually a non-breaking space or a line break), PDF page breaks leave form feeds, and
    some Register text carries HTML entities ("it&#39;s"). The pipeline's CSVs keep the
    source text as published. Where the lost character is a known letter ("caf�",
    "Fa�ade"), it is restored."""
    t = html.unescape(str(v)).replace("\x1a", "'")
    t = re.sub(r"\b([Cc])af�", r"\1afé", re.sub(r"\b([Ff])a�ade", r"\1açade", t))
    return re.sub(r"[\x00-\x08\x0b-\x1f�]", " ", t)


# What a page already says about a request stands when its text no longer finds a description:
# a page's text has lost the control characters that some descriptions are keyed with.
_kept = {c: list(df[c]) if c in df else [""] * len(df) for c in ("Letter Request", "Letter Response", "Letter OMB")}
df["Letter Request"] = [LETTER["request"].get(text_key(request_text(_ws(t), _ws(e))), "") or rule_request(e)
                        for t, e in zip(df["Title"], df["Explanation"])]
df["Letter Response"] = [LETTER["response"].get(text_key(_ws(a)), "") if _ws(a) else "" for a in df["Agency Response"]]
_omb = map(omb_latest, df["OMB Executive Response"], df["OMB Adopted Response"])
df["Letter OMB"] = [LETTER["omb"].get(text_key(_ws(o)), "") if _ws(o) else "" for o in _omb]
for _c in ("Letter Request", "Letter Response", "Letter OMB"):   # the letters' apostrophes are curly
    _new = df[_c].str.replace("'", "’", regex=False)
    _only = sum(1 for new, old in zip(_new, _kept[_c]) if old and not new)
    if _only:
        print(f"  {_c}: {_only} kept from the page, with none in letter_descriptions.csv")
    df[_c] = [new or old for new, old in zip(_new, _kept[_c])]


# Local data for the letters (letter_facts.py): a sentence or two from the City's open data
# about the request's site or need, with its source.
FACTS = load_letter_facts()
_keys = [site_key(i, l) for i, l in zip(df["Label ID"], df["Location"])]     # facts are keyed by site
# A park's inspection record stays out of a letter whose account of the request names other
# parks only: a board can copy one park's explanation under another park's title.
_PARK_NAME = re.compile(r"(?:[A-Z][\w.'’-]*\s+){1,4}(?:Park|Playground|Square|Garden|Field|Oval|Triangle)\b")
_PARK_WORDS = lambda s: set(re.sub(r"[^a-z0-9 ]", " ", s.lower()).split()) - {
    "park", "playground", "square", "garden", "field", "oval", "triangle", "the", "and", "of", "at"}


# Room for students in a school request, beyond shared.SCHOOL_CAPACITY: class size, classrooms, seating.
_ROOM = re.compile(r"class size|classrooms?|seating|student body", re.I)


def _letter_facts(k, described, text="", asks_money=False):
    named = [_PARK_WORDS(m.group(0)) for m in _PARK_NAME.finditer(described or "")]
    keep = []
    for f in FACTS.get(k, []):
        m = re.match(r"NYC Parks inspectors rated (?:the .+? at )?(.+?) unacceptable", f["t"])
        if f["k"] == "park_inspection" and m and named and not any(w & _PARK_WORDS(m.group(1)) for w in named):
            continue
        # A school's enrollment bears on a request for room, and shows how many students a
        # letter asking for money would serve. In any other letter (a status check on a ramp)
        # it is offered unchecked: "d": 0 starts it off in the panel.
        if f["k"] == "school" and not asks_money and not (SCHOOL_CAPACITY.search(text) or _ROOM.search(text)):
            f = {**f, "d": 0}
        keep.append(f)
    return keep


letter_facts = [_letter_facts(k, d, f"{t} {e}", p in ("funding", "advocacy") or a.endswith("elected officials"))
                for k, d, t, e, p, a in zip(_keys, df["Letter Request"], df["Title"], df["Explanation"],
                                            df["Follow-up Purpose"], df["Follow-up"])]


DATA = {"n": len(df),
        "c": {**{LABEL.get(c, c): packed(map(clean_text, df[c])) for c in DISPLAY if c not in ("Years Requested", "OMB Response")},
              **{k: packed(v) for k, v in omb_columns(list(map(clean_text, df["OMB Executive Response"])),
                                                      list(map(clean_text, df["OMB Adopted Response"]))).items()},
              **{"." + k: packed(map(clean_text, df[c])) for k, c in ATTRS.items() if (df[c].str.strip() != "").any()}},
        "facts": {i: f for i, f in enumerate(letter_facts) if f}}


FUNNEL = ("<svg viewBox='0 0 16 16' width='11' height='11' aria-hidden='true'>"
          "<path fill='currentColor' d='M1 3h14l-5.5 6.5V14l-3 1.5V9.5z'/></svg>")


def th(idx, label, cls, tip):
    lab = html.escape(label)
    return (f'<th class="{cls}" data-ci="{idx}" data-label="{lab}" title="{html.escape(tip)}"><div class="th-in">'
            f'<span class="th-lbl" role="button" tabindex="0">{lab}<span class="th-arrow"></span></span>'
            f'<button class="th-funnel" title="Filter this column" aria-label="Filter this column">{FUNNEL}</button>'
            f'</div></th>')


def col_cls(c):
    if c in WIDE:
        return "wide"
    if c == "Agency":
        return "agency"
    return "nowrap"


header_cells = "".join(th(i, LABEL.get(c, c), col_cls(c), TOOLTIP.get(c, "")) for i, c in enumerate(DISPLAY))
colgroup = "<colgroup>" + "".join(f"<col style='width:{PCT[c]}%'>" for c in DISPLAY) + "</colgroup>"



def asset(name):
    with open(os.path.join(HERE, "page", name), encoding="utf-8") as f:
        return f.read()


META = page_meta(f"FY{FY} NYC Community Board Budget Requests & Agency Responses",
                 f"Search the {len(df):,} budget requests that NYC community boards made for FY{FY}, read how the City "
                 "answered each one, and draft a follow-up letter.")
HEAD = f"""<!DOCTYPE html>
<html lang="en"><head><meta charset="utf-8"><link rel="icon" href="data:,">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>FY{FY} NYC Community Board Budget Requests &amp; Agency Responses</title>
{META}
<style>
{asset("dashboard.css")}</style></head><body>
"""
# ?year=2026&board=QCB2 style links: jump to that year's page before the table loads.
YEAR_REDIRECT = ("<script>(function(){var p=new URLSearchParams(location.search),y=p.get('year');"
                 "if(!y)return;var U=" + json.dumps(YEAR_URL) + ";p.delete('year');var qs=p.toString();"
                 "if(y!=='" + FY + "'&&Object.prototype.hasOwnProperty.call(U,y))location.replace(U[y]+(qs?'?'+qs:'')+location.hash);"
                 "else history.replaceState(null,'',location.pathname+(qs?'?'+qs:'')+location.hash);})();</script>")
STMT = f'<a id="stmtLink" href="{REPO_URL}" target="_blank" rel="noopener">FY{FY} Statement PDFs</a>'
REG = f'<a href="{REG_URL}" target="_blank" rel="noopener">Register of Community Board Budget Requests</a>'
OMB_NOTE = (f"OMB's answer is the one it gave with the Adopted Budget in {pub_month(_ad)}. Where it had answered "
            "differently with the Executive Budget, both are shown.") if _ad else (
            f"OMB's answer is the one it gave with the Executive Budget in {pub_month(_ex)}.")
if FROM_PDF:
    SOURCE = (f"The <b>Agency Response</b> comes from each board's {STMT}, and the <b>OMB Response</b> "
              f"from NYC Open Data's {REG}. {OMB_NOTE}")
else:
    SOURCE = (f"The <b>Agency Response</b> and the <b>OMB Response</b> both come from NYC Open Data's {REG}. {OMB_NOTE} "
              f"Titles are DCP's standard request categories, since boards' own titles begin in FY2026. "
              f"Agencies then mostly answered with standard phrases that take no position, so most stances read "
              f"Neutral/Unclear. For reference, see the {STMT}.")
CONTACTS_DIR = os.path.join(HERE, "contacts")


def load_contacts():
    """The follow-up letters' recipients: each board's Council Members (by share of the
    board's land area), its Borough President, and each agency's offices. See
    pipeline/contacts/README.md for sources."""
    def rd(name):
        p = os.path.join(CONTACTS_DIR, name)
        return pd.read_csv(p, dtype=str).fillna("").to_dict("records") if os.path.exists(p) else []
    office = lambda r: {"borough": r.get("borough", ""), "office": r.get("office", ""), "person": r.get("person", ""),
                        "title": r.get("title", ""), "email": r.get("email", ""), "form": r.get("form_url", ""),
                        "phone": r.get("phone", ""), "src": r.get("source_url", ""), "role": r.get("role", ""),
                        "boards": [b for b in r.get("boards", "").split("|") if b],
                        **({"type": r["requests"]} if r.get("requests") else {})}
    out = {"council": {}, "boardCouncil": {}, "bp": {}, "agency": {}, "asOf": ""}
    for r in rd("council_members.csv"):
        out["council"][r["council_district"]] = {"name": r["name"], "salutation": r["salutation"],
                                                 "email": r["email"], "url": r["url"]}
        out["asOf"] = max(out["asOf"], r.get("as_of", ""))
    for r in rd("board_council_districts.csv"):
        out["boardCouncil"].setdefault(r["board"], []).append([int(r["council_district"]), float(r["share"])])
    for r in rd("borough_presidents.csv"):
        out["bp"].setdefault(r["borough"], []).append(office(r))
    for r in rd("agency_contacts.csv"):
        out["agency"].setdefault(r["agency"], []).append(office(r))
    return out


parts = [HEAD, YEAR_REDIRECT, '<header>']
parts.append('<a class="backlink" href="/">&larr; Back to map</a> <span class="linksep">&middot;</span> '
             '<a class="backlink" id="planLink" href="/plan/">Next-cycle planner &rarr;</a> <span class="linksep">&middot;</span> '
             '<a class="backlink" id="sumLink" href="/summary/">Summary by agency and board</a> <span class="linksep">&middot;</span> '
             '<a class="backlink" id="storiesLink" href="/stories/">What boards say and ask for</a> <span class="linksep">&middot;</span> '
             '<a class="backlink report" href="#">Report a mistake</a>')
parts.append(f'<h1><span id="h1board">NYC Community Boards</span>: FY{FY} Budget Requests &amp; Agency Responses</h1>')
parts.append(f'<p class="sub">{SOURCE}{YEAR_NOTE.get(FY, "")}</p>')
# Each summary card filters the column it counts. Requests clears the Type and Agency
# Stance filters. The page script sets aria-pressed, and class "on" on Requests.
parts.append('<div class="cards" role="group" aria-label="Filter by type or agency stance">')
for k, key, col, tip in [
        ("Requests", "requests", "", "Show every type and stance. This clears the Type and Agency Stance filters."),
        ("Expense", "expense", "Type", "Show only expense requests. Click again to show both types."),
        ("Capital", "capital", "Type", "Show only capital requests. Click again to show both types."),
        ("Support", "support", "Agency Stance", "Show only requests the agency supports. Click again to show every stance."),
        ("Oppose", "oppose", "Agency Stance", "Show only requests the agency opposes. Click again to show every stance."),
        ("Neutral/Unclear", "neutral", "Agency Stance",
         "Show only requests where the agency takes no clear position. Click again to show every stance.")]:
    # Requests cannot be switched off, so it is a plain button and not a toggle.
    flt = f' data-col="{col}" data-val="{html.escape(k)}" aria-pressed="false"' if col else ""
    parts.append(f'<button type="button" class="card"{flt} title="{html.escape(tip)}">'
                 f'<span class="k">{k}</span><span class="v" data-card="{key}">0</span></button>')
parts.append('</div>')
parts.append('<div id="fuCards" class="fu-cards" aria-label="Follow-up counts"></div>')
parts.append('</header>')

parts.append('<div class="controls">')
parts.append('<select id="yearSel" class="commsel" title="Fiscal year" aria-label="Fiscal year" autocomplete="off">'
             + "".join(f'<option value="{y}"{" selected" if y == FY else ""}>FY{y}</option>' for y in YEARS)
             + '</select>')
parts.append('<input id="q" type="search" placeholder="Search all columns…">')
parts.append('<div class="bsel"><button id="boardBtn" class="commsel boardbtn" title="Filter by community board">Queens CB2 &#9662;</button>'
             '<div id="boardPanel" class="boardpanel" style="display:none">'
             '<input id="boardSearch" class="cm-search" placeholder="search boards…">'
             '<div class="cm-ctrl"><button type="button" class="cm-mini" data-act="all">All</button>'
             '<button type="button" class="cm-mini" data-act="none">None</button></div>'
             '<div class="cm-list" id="boardList">' + board_checklist + '</div></div></div>')
parts.append('<select id="commSel" class="commsel" '
             'title="Filter by Queens CB2\'s committees. CB2\'s own FY2027 requests follow its '
             'committee form. A model assigned the rest from what each committee covers.">'
             '<option value="">All committees</option>'
             + "".join(f'<option value="{html.escape(c)}">{html.escape(c)}</option>' for c in committees_list)
             + '</select>')
parts.append('<select id="fuSel" class="commsel" title="Filter by follow-up. Letters sent are marked in this browser only." '
             'aria-label="Filter by follow-up"><option value="">All follow-ups</option>'
             '<option value="__needs">Needs follow-up</option><option value="__unsent">Needs follow-up, not yet sent</option>'
             '<option value="__sent">Marked sent</option>'
             + "".join(f'<option value="{html.escape(a)}">{html.escape(a)}</option>' for a in FOLLOWUPS)
             + '<option value="__custom" hidden>Custom filter</option></select>')
_msort_opts = "".join(
    f'<option value="{i}.asc">{html.escape(LABEL.get(c, c))} ↑</option>'
    f'<option value="{i}.desc">{html.escape(LABEL.get(c, c))} ↓</option>'
    for i, c in enumerate(DISPLAY))
parts.append('<select id="msort" class="commsel msort" title="Sort rows" aria-label="Sort rows">'
             '<option value="">Sort by…</option>' + _msort_opts + '</select>')
parts.append('<button id="dlBtn" class="dlbtn" title="Download the current filtered view as CSV">&#8595; Download CSV</button>')
parts.append(f'<span class="hint">Click a column name to sort, or its {FUNNEL} to filter. '
             'Click a value in a row to show only that value.</span>')
parts.append('<span id="count" class="count"></span>')
parts.append('</div>')
parts.append('<div id="notice" class="notice" style="display:none" role="status"></div>')
parts.append('<div id="chips" class="chips" aria-label="Active column filters"></div>')

parts.append('<div class="wrap"><table>' + colgroup + '<thead><tr>' + header_cells + '</tr></thead><tbody>')
parts.append('</tbody></table></div>')
parts.append('<noscript><p class="notice">This page needs JavaScript to show the requests.</p></noscript>')
parts.append('<script type="application/json" id="cbData">' + script_json(DATA) + '</script>')
parts.append('<script>window.pageYear=' + json.dumps(FY) + ';window.boardPdf=' + json.dumps(board_pdf)
             + ';window.repoUrl=' + json.dumps(REPO_URL) + ';window.boardName=' + json.dumps(board_name)
             + ';window.boardFull=' + json.dumps(board_full) + ';window.yearUrl=' + json.dumps(YEAR_URL)
             + ';window.filterKind=' + json.dumps(FILTER_KIND) + ';window.noRequests=' + json.dumps(NO_REQUESTS)
             + ';window.contacts=' + script_json(load_contacts())
             + ';</script>')
parts.append("<script>\n" + asset("table.js") + "</script>")
parts.append(asset("letter_panel.html"))
parts.append("<script>\n" + asset("letters.js") + "</script>")
parts.append(report_script())
parts.append("</body></html>\n")

with open(OUT, "w", encoding="utf-8") as f:
    f.write("\n".join(parts))

print(f"Wrote {OUT}  ({len(df)} rows, {len(DISPLAY)} columns)")
