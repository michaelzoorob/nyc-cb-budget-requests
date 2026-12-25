"""Logic shared by every fiscal year's builder: request ids, agency stance,
committee assignment, agency names, and which Register publications make up
each year.

build_statement_sheet.py (PDF years) and build_register_year.py (Register-only
years) both import from here, so a request gets the same id, stance rule and
committee lookup whichever source it came from.
"""
import difflib
import hashlib
import html
import os
import re

# Fiscal years on the dashboard. PDF_YEARS have per-request agency responses in
# their Statement PDFs, fuller than the Register's for FY2027. The other years
# take every column from the Register: their PDFs either have no responses
# (FY2017-FY2023) or repeat the Register's text (FY2024-FY2025).
YEARS = ["2027", "2026", "2025", "2024", "2023", "2022", "2021", "2020"]
LATEST = YEARS[0]
PDF_YEARS = {"2027", "2026"}

# Register publications for each fiscal year, read off the Register itself
# (NYC Open Data vn4m-mk4t). Each year has a January agency round (responded_by
# holds an agency code), an April/May OMB round with the Executive Budget and a June
# OMB round with the Adopted Budget, which is "" here until it is out. FY2027's agency
# round is stamped 20270217 in the Register, apparently for 20260217.
PUBLICATIONS = {  # fiscal year: (agency round, OMB Executive round, OMB Adopted round)
    "2027": ("20270217", "20260512", "20260630"),
    "2026": ("20250116", "20250501", "20250630"),
    "2025": ("20240116", "20240424", "20240630"),
    "2024": ("20230112", "20230428", "20230630"),
    "2023": ("20220216", "20220426", "20220614"),
    "2022": ("20210114", "20210426", "20210630"),
    "2021": ("20200116", "20200416", "20200701"),
    "2020": ("20190207", "20190425", "20190619"),
}


SITE_URL = "https://nyc-cb-budget-requests.vercel.app"


def page_meta(title, desc):
    """The tags that give a shared link a title, description and picture. They carry no
    og:url or canonical address, because statecapacityecosystem.com serves a copy of these
    pages and a link to the copy should open the copy. The picture is home/build_preview.js's."""
    t, d = html.escape(title), html.escape(desc)
    return (f'<meta name="description" content="{d}">\n'
            '<meta property="og:type" content="website">\n'
            '<meta property="og:site_name" content="NYC Community Board Budget Requests">\n'
            f'<meta property="og:title" content="{t}">\n'
            f'<meta property="og:description" content="{d}">\n'
            f'<meta property="og:image" content="{SITE_URL}/preview.png">\n'
            '<meta property="og:image:width" content="1200">\n'
            '<meta property="og:image:height" content="630">\n'
            '<meta property="og:image:alt" content="A map of New York City\'s 59 community districts">\n'
            '<meta name="twitter:card" content="summary_large_image">')


def report_script():
    """The script behind each page's "Report a mistake" links."""
    with open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "page", "report.js"), encoding="utf-8") as f:
        return "<script>\n" + f.read() + "</script>"


def rounds(fy):
    """The Register publications that are out for a year."""
    return [p for p in PUBLICATIONS[fy] if p]


BORO_ABBR = {"1": "M", "2": "BX", "3": "BK", "4": "Q", "5": "SI"}
# The open Register codes boroughs ALPHABETICALLY (1=Bronx, 2=Brooklyn, 3=Manhattan,
# 4=Queens, 5=Staten Island) -- NOT the standard 1=Manhattan. Map our standard code
# (used for the PDF/board label) to the Register's code for the join.
REG_BORO = {"1": "3", "2": "1", "3": "2", "4": "4", "5": "5"}
REG_BORO_ABBR = {"1": "BX", "2": "BK", "3": "M", "4": "Q", "5": "SI"}

# DCP names each district's 2020 tabulation area for its main neighborhoods, joined
# with hyphens ("QN02 Long Island City-Sunnyside-Woodside (CD 2 Approximation)").
# The planner and the home map show them. HYPHENATED names have hyphens of their own.
CDTA_URL = "https://data.cityofnewyork.us/resource/xn3r-zk6y.json?$select=borocode,cdta2020,cdtaname,cdtatype&$limit=100"
HYPHENATED = ("Bedford-Stuyvesant", "Co-op City", "Mid-Island")


def area_names(rows):
    """The CDTA dataset's rows -> {"QCB2": "Long Island City, Sunnyside, Woodside", ...} for the 59 districts."""
    out = {}
    for r in rows:
        if r["cdtatype"] != "0":  # 1 = park or airport
            continue
        name = re.fullmatch(r"[A-Z]{2}\d\d (.+) \(CD \d+ (?:Equivalent|Approximation)\)", r["cdtaname"]).group(1)
        for h in HYPHENATED:
            name = name.replace(h, h.replace("-", "\0"))
        out[f"{BORO_ABBR[r['borocode']]}CB{int(r['cdta2020'][2:])}"] = ", ".join(p.replace("\0", "-") for p in name.split("-"))
    return out


def statement_issues(narratives, code):
    """The issues a board named most pressing in its latest parsed Statement (narratives.json),
    as DCP prints them or as the board wrote them in: "QCB2" -> ["Affordable Housing", ...]."""
    boro, num = re.fullmatch(r"([A-Z]+)CB(\d+)", code).groups()
    pdf = f"{ {'M': 'MN', 'BX': 'BX', 'BK': 'BK', 'Q': 'QN', 'SI': 'SI'}[boro]}{int(num):02d}"
    years = sorted((k for k in narratives if k.endswith("_" + pdf) and narratives[k]["top3"]), reverse=True)
    if not years:
        return []
    return [x.get("write_in") or "Other" if x["issue"].lower().startswith("other - write in") else x["issue"]
            for x in narratives[years[0]]["top3"]]


AGENCY = {
    "DCP": "Department of City Planning", "DOT": "Department of Transportation",
    "DCAS": "Department of Citywide Administrative Services",
    "DEP": "Department of Environmental Protection",
    "DPR": "Department of Parks & Recreation", "NYPD": "Police Department",
    "FDNY": "Fire Department", "DSNY": "Department of Sanitation",
    "DOE": "Department of Education", "DOHMH": "Dept. of Health & Mental Hygiene",
    "HPD": "Housing Preservation & Development", "DOB": "Department of Buildings",
    "DOITT": "Office of Technology & Innovation (DoITT)",
    "DFTA": "Department for the Aging", "DYCD": "Youth & Community Development",
    "HRA": "Human Resources Administration", "HHC": "NYC Health + Hospitals",
    "DCLA": "Department of Cultural Affairs", "SBS": "Small Business Services",
    "QL": "Queens Public Library", "NYCTA": "MTA / NYC Transit",
    "SCA": "School Construction Authority", "EDC": "Economic Development Corporation",
    "NYCHA": "NYC Housing Authority", "NYPL": "New York Public Library",
    "BPL": "Brooklyn Public Library", "DHS": "Department of Homeless Services",
    "OMB": "Office of Management & Budget", "ACS": "Administration for Children's Services",
    "LPC": "Landmarks Preservation Commission", "MOCJ": "Mayor's Office of Criminal Justice",
    "NYCEM": "NYC Emergency Management", "DCWP": "Dept. of Consumer & Worker Protection",
    "MOME": "Mayor's Office of Media & Entertainment",
    "CECM": "Citywide Event Coordination & Management",
    "CUNY": "City University of New York",
    "TLC": "Taxi and Limousine Commission",
}
AGENCY_ABBR = {v: k for k, v in AGENCY.items()}

# The Register spells some agencies differently from the dashboard (and older
# years use old agency names). Map them onto the dashboard's names so the
# Agency filter treats each agency as one across years. Renamed agencies map to
# their successor: DoITT -> OTI, Consumer Affairs -> DCWP, OEM -> NYCEM.
REGISTER_AGENCY_NAMES = {
    "Department of Parks and Recreation": "Department of Parks & Recreation",
    "Department of Housing Preservation & Development": "Housing Preservation & Development",
    "Department of Housing Preservation and Development": "Housing Preservation & Development",
    "Department of Health and Mental Hygiene": "Dept. of Health & Mental Hygiene",
    "Transit Authority": "MTA / NYC Transit",
    "Department of Youth & Community Development": "Youth & Community Development",
    "Housing Authority": "NYC Housing Authority",
    "Department of Small Business Services": "Small Business Services",
    "Mayor's Office of Management and Budget": "Office of Management & Budget",
    "Health and Hospitals Corporation": "NYC Health + Hospitals",
    "Queens Borough Public Library": "Queens Public Library",
    "Dept of Information Technology & Telecommunication": "Office of Technology & Innovation (DoITT)",
    "Department of Consumer and Worker Protection": "Dept. of Consumer & Worker Protection",
    "Department of Consumer Affairs": "Dept. of Consumer & Worker Protection",
    "Office of Emergency Management": "NYC Emergency Management",
    "Citywide Event Coordination and Management": "Citywide Event Coordination & Management",
    "Mayor's Office of Media and Entertainment": "Mayor's Office of Media & Entertainment",
    "Taxi and Limousine Commission": "Taxi and Limousine Commission",
}


# Agencies answered in two vocabularies. FY2026+ uses "Agency supports / does not
# support ...". FY2020-FY2025 uses OMB's standard dispositions, where "will (try to)
# accommodate", "would support" and "in favor of" mean support and "not recommended for
# funding" means opposition. Dispositions that take no position ("further study is needed", "funds
# are insufficient", "contact the agency") stay Neutral/Unclear. The older phrases
# change no FY2026-FY2027 row.
OPPOSE_PHRASES = ("does not support", "not recommended for funding", "does not recommend")
SUPPORT_PHRASES = ("supports", "would support", "recommends funding", "in favor of", "will accommodate",
                   "will try to accommodate")


def stance(resp):
    """Classify from the leading disposition sentence only -- incidental phrases
    later in the prose ("NYC supports 100,000 youth jobs...") must not count."""
    t = " ".join(("" if resp is None else str(resp)).split()).strip()
    if not t or t.lower() == "nan":
        return "Neutral/Unclear"
    first = re.split(r"(?<=[.!?])\s", t)[0].lower()
    if any(p in first for p in OPPOSE_PHRASES):
        return "Oppose"
    if any(p in first for p in SUPPORT_PHRASES):
        return "Support"
    return "Neutral/Unclear"


_URL_END = re.compile(r"(?:https?://|www\.)\S*$")
_WEB_EXT = r"\.(?:page|pdf|html?|shtml|aspx?|php)\b"


def _url_continues(prev, nxt):
    """True when `prev` ends inside a URL that the next line continues."""
    m = _URL_END.search(prev)
    if not m:
        return False
    url, tok = m.group(), nxt.split(" ", 1)[0]
    if url[-1] in ")]},;:!'\"":
        return False
    if url.endswith("."):                       # "bayview." / "page." vs a sentence's end
        return bool(re.match(_WEB_EXT[2:], tok))
    return bool(tok[:1] in "-/?=&#%" or re.search(r"[/=?&%]|-\w|" + _WEB_EXT, tok)
                or re.fullmatch(r"\d+[.,;:)]?", tok))


def join_wrapped(parts):
    """Join a text cell's wrapped lines. A line that ends in a hyphen joined to a word
    ("contact-" / "form.shtml", "well-" / "being") continues without a space, and so
    does a URL broken across lines (".../article/?" / "kanumber=KA-02491"); the Register
    prints these whole. A spaced dash ("Avenue -") keeps its space."""
    out = ""
    for part in parts:
        part = part.strip()
        if not part:
            continue
        glue = out and (re.search(r"\S-$", out) or _url_continues(out, part))
        out = out + part if glue else (f"{out} {part}" if out else part)
    return out


def norm(s):
    return re.sub(r"[^a-z0-9 ]", "", str(s).lower()).strip()


# Citywide agency -> CB2-style committee defaults, following CB2's own form
# assignments (DOT->Transportation, HPD/DCP/DOB/SBS->Land Use, DEP/NYPD/QL->City
# Services, DCAS/DOITT->Engagement and Inclusion...) and extended to agencies CB2
# never used. Anything unlisted falls to "City Services".
COMMITTEES = {"Land Use", "Small Business and Local Economy", "Transportation", "Parks and Environment",
              "Health and Human Services", "Arts and Culture", "Engagement and Inclusion", "City Services"}

AGENCY_COMMITTEE = {
    "DOT": "Transportation", "NYCTA": "Transportation",
    "DPR": "Parks and Environment",
    "DCP": "Land Use", "HPD": "Land Use", "DOB": "Land Use",
    "SBS": "Small Business and Local Economy",
    "NYCHA": "Land Use", "EDC": "Land Use", "LPC": "Land Use",
    "DCLA": "Arts and Culture", "MOME": "Arts and Culture",
    # (DCAS/DOITT intentionally NOT mapped to CB2's "Engagement and Inclusion" --
    # that reflects CB2's language-access asks; citywide their requests are
    # facilities/IT, i.e. City Services.)
    "DOHMH": "Health and Human Services", "HHC": "Health and Human Services",
    "HRA": "Health and Human Services", "DFTA": "Health and Human Services",
    "DYCD": "Health and Human Services", "ACS": "Health and Human Services",
    "DHS": "Health and Human Services",
}


# Whole words only. A bare substring test for "esol" matched r-ESOL-ution and
# r-ESOL-ve, which put 35 unrelated requests into Engagement and Inclusion.
# "language accessibility" is spelled out because it means language access.
EI_KEYWORDS = re.compile(r"\b(esol|language access(?:ibility)?|immigrants?)\b")


def infer_committees(title, expl, ab):
    """Fallback CB2-taxonomy guess, used only for requests with no entry in
    committee_labels.csv (e.g. a new fiscal year before it has been labeled).
    Agency decides the primary committee; the language-access/immigrant keyword
    only APPENDS Engagement and Inclusion (never replaces the topic). No
    memorial/monument rule here -- citywide it false-positives on park names
    ("Flushing Memorial Field") and landmark mentions."""
    t = (str(title) + " " + str(expl)).lower()
    out = [AGENCY_COMMITTEE.get(ab, "City Services")]
    if EI_KEYWORDS.search(t) and "Engagement and Inclusion" not in out:
        out.append("Engagement and Inclusion")
    return out


# Model-assigned committees, produced by label_committees/ (see its README) and
# keyed by request_id().
LABELS_CSV = os.path.join(os.path.dirname(os.path.abspath(__file__)), "committee_labels.csv")


def request_id(board, title, expl):
    """Stable id for one request: survives re-parsing, changes if the text changes.
    Identical requests in different years share an id, and so share a label."""
    return hashlib.sha1(f"{board}|{norm(title)}|{norm(expl)}".encode()).hexdigest()[:12]


def response_key(agency_response, omb_response):
    """Follow-up labels are keyed by the pair of responses: requests that got the same
    two responses share one label (label_followup/). The OMB response is omb_for_label()'s."""
    t = lambda x: " ".join(str(x).split()).lower()
    return hashlib.sha1(f"{t(agency_response)}||{t(omb_response)}".encode()).hexdigest()[:12]


# OMB answers each request twice, with the Executive Budget and with the Adopted Budget, and
# mostly repeats itself. These make no difference between two of its answers: the lines that
# back the agency's position, the "remove request" and "resubmit request" that FY2026's
# Executive answers carried, the name of the budget, and two ways of putting a stock answer.
_OMB_FORM = [(re.compile(rx, re.I), to) for rx, to in (
    (r"^OMB supports the agency.s position as follows:|(?<=\S)\s*OMB supports (?:the agency.s position|this)\.?$", " "),
    (r";\s*(?:remove|resubmit) request\b|\b(?:executive|adopted|preliminary)\b", " "),
    (r"(?<=\d) for FY ?\d+", " "),
    (r"further investigation of this request is needed", "further investigation is required"),
    (r"the agency has stated that they will try to accommodate this request with existing resources",
     "the agency will try to accommodate this issue within existing resources"))]
# Lines that say nothing of the request. OMB gave the first to 2,363 FY2026 requests in place of
# its Executive answer, and that answer still stands beside it.
_OMB_NOTHING = {"for more information please contact the agency",
                "please contact the agency directly and promptly for more information"}


def omb_core(text):
    """An OMB answer's substance, to compare two of them."""
    t = " ".join(html.unescape(str(text)).split())
    for rx, to in _OMB_FORM:
        t = rx.sub(to, t)
    return " ".join(re.sub(r"\W+", " ", t).lower().split())


def omb_shown(executive, adopted):
    """Which of OMB's two answers the page shows and the letters cite:
    ""   the Executive answer; the Register has no Adopted one
    "a"  the Adopted answer; the Executive one said the same
    "b"  both, since they differ; letters cite the Adopted one
    "e"  both; the Adopted one says nothing of the request, so letters cite the Executive one"""
    if not str(adopted).strip():
        return ""
    if omb_core(adopted) == omb_core(executive) or not str(executive).strip():
        return "a"
    return "e" if omb_core(adopted) in _OMB_NOTHING else "b"


def omb_latest(executive, adopted):
    """OMB's latest answer that says something, which the letters cite."""
    return adopted if omb_shown(executive, adopted) in ("a", "b") else executive


def omb_for_label(executive, adopted):
    """The OMB answer a follow-up label is keyed by. An Adopted answer that says what the
    Executive one said keeps the Executive one's label."""
    return adopted if omb_shown(executive, adopted) == "b" or not str(executive).strip() else executive


# Plain-language descriptions for the follow-up letters (label_letters/): what a request
# asked for, and what an agency or OMB said in response. Keyed by the text described.
LETTER_CSV = os.path.join(os.path.dirname(os.path.abspath(__file__)), "letter_descriptions.csv")


def text_key(s):
    """Key for a letter description: the text it describes, with whitespace and case
    normalized. A request's text is its title and explanation joined by ' || '."""
    return hashlib.sha1(" ".join(str(s).split()).lower().encode()).hexdigest()[:12]


def request_text(title, expl):
    return f"{title} || {expl}"


FACTS_CSV = os.path.join(os.path.dirname(os.path.abspath(__file__)), "letter_facts.csv")


# A school request about room for students: crowding, seats, a new school, an addition.
# letter_facts.py uses it to choose a school's enrollment fact, and the letter panel starts
# that fact unchecked for a request that does not match it.
SCHOOL_CAPACITY = re.compile(r"overcrowd|capacity|\bseats?\b|annex|addition|expan|new school|extension|trailers?|"
                             r"\bTCUs?\b|portable classrooms?|enrollment", re.I)


def load_letter_facts():
    """{Label ID: [{"k": kind, "t": text, "s": source, "u": url}, ...]} from letter_facts.py."""
    import pandas as pd
    out = {}
    if os.path.exists(FACTS_CSV):
        d = pd.read_csv(FACTS_CSV, dtype=str).fillna("")
        for i, k, t, s, u in zip(d["label_id"], d["kind"], d["text"], d["source"], d["url"]):
            out.setdefault(i, []).append({"k": k, "t": t.replace("'", "’"), "s": s, "u": u})
    return out


def load_letter_descriptions():
    """{kind: {key: description}} for kinds 'request', 'response' and 'omb'."""
    import pandas as pd   # imported here, like the other loaders, so shared.py stays light
    out = {"request": {}, "response": {}, "omb": {}}
    if os.path.exists(LETTER_CSV):
        d = pd.read_csv(LETTER_CSV, dtype=str).fillna("")
        for k, i, t in zip(d["kind"], d["id"], d["text"]):
            out.setdefault(k, {})[i] = t
    return out


def load_labels():
    if not os.path.exists(LABELS_CSV):
        return {}
    import pandas as pd
    lab = pd.read_csv(LABELS_CSV, dtype=str).fillna("")
    return {i: [c for c in (p, s) if c] for i, p, s in zip(lab["id"], lab["primary"], lab["secondary"])}


# Committees a board assigned itself: Queens CB2's for FY2027, from the form its committees filed
# their requests with (label_committees/from_form.py). They override the model's labels, for
# that year only.
FORM_COMMITTEES_CSV = os.path.join(os.path.dirname(os.path.abspath(__file__)), "form_committees.csv")


def load_form_committees(fy):
    import csv
    with open(FORM_COMMITTEES_CSV, encoding="utf-8", newline="") as f:
        return {r["id"]: r["committees"].split("|") for r in csv.DictReader(f) if r["fiscal_year"] == fy}


# Hand overrides (MZ's judgment where the standardized leading disposition is
# misleading). Keyed by (fiscal year, board, normalized title).
STANCE_OVERRIDE = {
    # "Agency supports but cannot accommodate" -- but the prose says Parks only
    # supports IF a formalized dog-run group exists, and none does, so Parks
    # currently does not support the funding ask.
    ("2027", "QCB1", "whitey ford field dogpark request"): "Oppose",
}

COLS = ["Priority", "Type", "Board", "Agency", "Title", "Explanation",
        "Agency Response", "OMB Executive Response", "OMB Adopted Response",
        "Agency Stance (MZ added)", "Committees",
        # The request id the committee label is keyed by. It is request_id(Board, Title,
        # Explanation) except where a title was restored after the label was assigned
        # (FY2026 Bronx boards), so the labeling scripts read it from here.
        "Label ID",
        # The Register's tracking code (blank for requests the Register lacks). Agencies
        # and OMB file requests under it, so follow-up letters cite it.
        "Tracking Code",
        # The request's site as the Register records it (FY2020-FY2025), written as the
        # FY2026+ Statements write theirs: "Street - Cross street & Cross street". The
        # Statements put it at the start of the explanation instead, so this is blank there.
        "Location"]


def site_key(label_id, location):
    """A request's key for anything tied to its site: request_locations.csv, the letters'
    local data and the judged pairs of one text at two sites (label_repeats/). The Label ID
    hashes the request's text, and a board can send the same text for two sites (Queens
    CB13's "Repave roadway." for several streets), so a request with a Register site adds
    "@" and a short hash of it."""
    loc = " ".join(str(location).split()).lower()
    return f"{label_id}@{hashlib.md5(loc.encode()).hexdigest()[:6]}" if loc else label_id


def format_location(street, cross1, cross2):
    """The Register's site fields as one line: "A - B & C" (B and C may be the same street,
    which marks the intersection of A and B), "A & B" with one cross street, "B & C" with no
    street, or one name alone."""
    # The Register cuts each field at 32 characters, which leaves "335 Central Avenue,
    # Brooklyn, Ne"; a trailing borough or city is dropped.
    tidy = lambda v: re.sub(r",\s*(?:manhattan|brooklyn|bronx|queens|staten island|new york|ny)\b.*$", "",
                            " ".join(str(v).split()), flags=re.I).strip(" ,")
    a, b, c = (tidy(v) for v in (street, cross1, cross2))
    if a and b and c:
        return f"{a} - {b} & {c}"
    if a and (b or c):
        return f"{a} & {b or c}"
    if b and c:
        return f"{b} & {c}" if b.lower() != c.lower() else b
    return a or b or c


# Street words spelled one way, so "East 49th Street" and "E 49 St" read alike.
STREET_WORDS = {"street": "st", "avenue": "ave", "av": "ave", "boulevard": "blvd", "road": "rd", "place": "pl",
                "parkway": "pkwy", "drive": "dr", "east": "e", "west": "w", "north": "n", "south": "s",
                "lane": "ln", "court": "ct", "terrace": "ter", "expressway": "expy", "expwy": "expy",
                "highway": "hwy", "square": "sq", "plaza": "plz", "turnpike": "tpke", "saint": "st"}
STREET_TYPES = {"st", "ave", "rd", "pl", "dr", "ter", "ln", "ct", "blvd", "pkwy", "loop", "way", "walk"}


def street_name(s):
    s = re.sub(r"[^a-z0-9 ]", " ", str(s).lower())
    s = re.sub(r"\b([nsew])(\d)", r"\1 \2", s)                 # e49th -> e 49th
    s = re.sub(r"\b(\d+)(?:st|nd|rd|th)\b", r"\1", s)           # 49th -> 49
    words = [STREET_WORDS.get(w, w) for w in s.split()]
    while len(words) > 1 and words[0].isdigit() and words[1] not in STREET_TYPES:
        words = words[1:]                                        # a house number: 2150 university ave
    return " ".join(words)


def parse_site(location, explanation=""):
    """A request's site as (main street, cross streets, parsed), or None when it names none.

    The site is the Register's Location (FY2020-FY2025) or the "Location: ..." line that
    opens an FY2026+ Statement explanation. That line runs into the text, so when it has no
    cross street to end on, parsed is False and the main street holds its opening words."""
    loc = " ".join(str(location).split())
    if loc:
        main, rest = loc.split(" - ", 1) if " - " in loc else ("", loc)
        parts = [p for p in rest.split(" & ") if p.strip()]
        if not main:
            main, parts = parts[0], parts[1:]
        return street_name(main), [street_name(p) for p in parts], True
    m = re.match(r"\s*Location:\s*(.+)", str(explanation), re.S)
    if not m:
        return None
    raw = " ".join(m.group(1).split())
    m1 = re.match(r"(.{1,60}?)\s+-\s+(.{1,60}?)\s+&\s+(\S+(?:\s+\S+){0,3})", raw)
    m2 = None if m1 else re.match(r"(.{1,60}?)\s+&\s+(\S+(?:\s+\S+){0,3})", raw)
    if m1:
        return street_name(m1.group(1)), [street_name(m1.group(2)), street_name(m1.group(3))], True
    if m2:
        return street_name(m2.group(1)), [street_name(m2.group(2))], True
    return street_name(raw[:80]), [], False


def _same_street(a, b):
    """Two street names that agree, allowing for a name the Register cut short."""
    if not a or not b:
        return False
    if a == b:
        return True
    ta, tb = a.split(), b.split()
    n = min(len(ta), len(tb))
    if ta[:n] == tb[:n] and (n >= 2 or len(ta[0]) >= 5):
        return True
    return re.findall(r"\d+", a) == re.findall(r"\d+", b) and difflib.SequenceMatcher(None, a, b).ratio() >= 0.9


def site_match(x, y):
    """"same" when two sites (parse_site) are plainly one place, else "judge".

    A request without a site matches any. Two sites match when their main streets agree and
    their cross streets overlap, or one names none, or when they name one corner the other
    way round. Anything else needs a reader: a board may send one text for several sites,
    and the Register may name one site in several ways (label_repeats/README.md)."""
    if x is None or y is None:
        return "same"
    (ma, ca, pa), (mb, cb, pb) = x, y
    if not (pa and pb):                       # an FY2026+ line without a cross street: its opening words
        raw, other = (ma, mb) if not pa else (mb, ma)
        return "same" if raw.startswith(other) or _same_street(raw[:len(other)], other) else "judge"
    near = lambda s, xs: any(_same_street(s, c) or c.startswith(s + " ") or s.startswith(c + " ") for c in xs)
    if _same_street(ma, mb):
        xa = [c for c in ca if c and not _same_street(c, ma)]
        xb = [c for c in cb if c and not _same_street(c, mb)]
        return "same" if not xa or not xb or any(near(c, xb) for c in xa) else "judge"
    return "same" if near(ma, cb) and near(mb, ca) else "judge"


# Added to every year's CSV by add_followup(), from followup_labels.csv (label_followup/).
FOLLOWUP_COLS = ["Follow-up", "Follow-up Purpose", "Follow-up Why", "Follow-up Contact", "Follow-up URL",
                 "Follow-up Agency"]   # the agency a response points to, when it is not the request's agency
FOLLOWUP_CSV = os.path.join(os.path.dirname(os.path.abspath(__file__)), "followup_labels.csv")


# Bodies that responses point to, under the one name the contact directory uses.
BODY_ALIASES = {
    "port authority": "Port Authority of New York and New Jersey",
    "hcr": "NYS Homes and Community Renewal",
    "nys hcr": "NYS Homes and Community Renewal",
    "nys division of housing and community renewal": "NYS Homes and Community Renewal",
    "nys dec": "NYS Department of Environmental Conservation",
    "ny state department of health": "NYS Department of Health",
    "office of veteran's affairs": "Department of Veterans' Services",
    "mayor's office of veterans affairs": "Department of Veterans' Services",
    "hydc": "Hudson Yards Development Corporation",
    "mayor's office on food policy": "Mayor's Office of Food Policy",
    "dept. of records": "Department of Records and Information Services",
    "mopt": "Mayor's Office to Protect Tenants",
    "panynj": "Port Authority of New York and New Jersey",
    "department of records": "Department of Records and Information Services",
    "mayor's office of people with disabilities": "Mayor's Office for People with Disabilities",
    "office of technology & innovation": "Office of Technology & Innovation (DoITT)",   # the data's own name
    "sla/atap": "NYS Liquor Authority",
    "department of transportation and economic development corporation": "Department of Transportation",
}
# Labels that describe an agency without naming one ("the appropriate agency"). A letter can't be
# addressed to them, so it goes to the agency that responded and asks which agency to write to.
UNNAMED_BODY = re.compile(r"^(?:the )?(?:(?:appropriate|responsible|relevant|another|other|individual) (?:city )?agenc(?:y|ies)"
                          r"|relevant agency/covered organization|city agency that owns the property"
                          r"|agency with jurisdiction over the property|state and federal agencies|federal government"
                          r"|new york state|community councils|private ferry operators|business improvement district)$", re.I)


# Years with no requests published for a board, in the Register or in a Statement. A page must not
# read such a year as one in which the board didn't ask. tests/ checks this against the pages.
NO_REQUESTS = {"BKCB6": ["2020", "2025"], "BKCB12": ["2025"]}


def canonical_body(name):
    """'Port Authority of New York and New Jersey (PANYNJ)' -> 'Port Authority of New York
    and New Jersey'; 'HCR' -> 'NYS Homes and Community Renewal'. Of several bodies joined
    by ';', the first is kept. A label that names no one ("the appropriate agency") gives ''."""
    first = str(name).split(";")[0]
    acronym = re.search(r"\(([A-Za-z&.]{2,})\)", first)
    if acronym and acronym.group(1).lower() in BODY_ALIASES:
        return BODY_ALIASES[acronym.group(1).lower()]
    n = re.sub(r"\s*\([^)]*\)", "", first).strip()
    return "" if UNNAMED_BODY.match(n) else BODY_ALIASES.get(n.lower(), n)


def add_followup(df):
    """Append the follow-up columns, looked up by the pair of responses. Returns the new
    frame and the number of requests whose responses have no follow-up label yet."""
    lab = {}
    if os.path.exists(FOLLOWUP_CSV):
        import pandas as pd
        f = pd.read_csv(FOLLOWUP_CSV, dtype=str).fillna("")
        lab = {r["id"]: r for r in f.to_dict("records")}
    keys = [response_key(a, omb_for_label(o, ad)) for a, o, ad in
            zip(df["Agency Response"], df["OMB Executive Response"], df["OMB Adopted Response"])]
    df = df.copy()
    for col, field in zip(FOLLOWUP_COLS, ["action", "purpose", "why", "contact", "url", "agency"]):
        df[col] = [lab[k].get(field, "") if k in lab else "" for k in keys]
    df["Follow-up Agency"] = [canonical_body(a) if a else "" for a in df["Follow-up Agency"]]
    return df, sum(k not in lab for k in keys)
