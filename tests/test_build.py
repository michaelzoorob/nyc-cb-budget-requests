#!/usr/bin/env python3
"""Checks that run from the repo alone, with no downloads:

- every generated page is what its sources build today (run FROM_PAGES=1 ./update.sh if not)
- the data files the pages and letters read are complete and consistent

    python3 -m unittest discover tests
"""
import csv
import filecmp
import json
import os
import re
import subprocess
import sys
import tempfile
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PIPELINE = os.path.join(ROOT, "pipeline")
sys.path.insert(0, PIPELINE)
from page_data import page_path, rows_from_page  # noqa: E402
from shared import COMMITTEES, LATEST, NO_REQUESTS, YEARS, load_form_committees, omb_latest, omb_shown  # noqa: E402
from topics import TOPICS  # noqa: E402

BOARD = re.compile(r"(M|BX|BK|Q|SI)CB\d+")


def run(script, *args):
    r = subprocess.run([sys.executable, os.path.join(PIPELINE, script), *args], capture_output=True, text=True, cwd=ROOT)
    assert r.returncode == 0, r.stderr[-2000:]


def table(name):
    with open(os.path.join(PIPELINE, name), encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f))


class Pages(unittest.TestCase):
    """The committed pages match the templates, scripts, labels and contacts in pipeline/."""

    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        cls.data = os.path.join(cls.tmp.name, "data")
        run("page_data.py", cls.data)

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def same(self, built, committed):
        self.assertTrue(filecmp.cmp(built, os.path.join(ROOT, committed), shallow=False),
                        f"{committed} is out of date: run FROM_PAGES=1 ./update.sh")

    def test_dashboards(self):
        for fy in YEARS:
            with self.subTest(fy=fy):
                out = os.path.join(self.tmp.name, f"{fy}.html")
                run("generate_cb2_html.py", "--fy", fy, "--from-page", page_path(fy), out)
                self.same(out, os.path.relpath(page_path(fy), ROOT))

    def test_summary(self):
        out = os.path.join(self.tmp.name, "summary.html")
        run("build_summary.py", self.data, out)
        self.same(out, "summary/index.html")

    def test_stories(self):
        out = os.path.join(self.tmp.name, "stories")
        run("build_stories.py", self.data, out)
        for name in os.listdir(out):
            with self.subTest(name=name):
                self.same(os.path.join(out, name), os.path.join("stories", name))


class Data(unittest.TestCase):
    def test_requests(self):
        for fy in YEARS:
            d = rows_from_page(page_path(fy))
            with self.subTest(fy=fy):
                self.assertGreater(len(d), 3000)
                self.assertTrue(d["Board"].map(lambda b: bool(BOARD.fullmatch(b))).all())
                self.assertTrue(d["Type"].isin(["Capital", "Expense"]).all())
                self.assertTrue(d["Agency Stance (MZ added)"].isin(["Support", "Oppose", "Neutral/Unclear"]).all())
                self.assertTrue((d["Label ID"] != "").all())
                codes = d["Tracking Code"][d["Tracking Code"] != ""]
                self.assertEqual(codes.nunique(), len(codes), "a tracking code repeats")

    def test_years_without_requests(self):
        """shared.NO_REQUESTS lists exactly the boards missing from a year's page."""
        have = {fy: set(rows_from_page(page_path(fy))["Board"]) for fy in YEARS}
        gaps = {b: sorted(fy for fy in YEARS if b not in have[fy]) for b in set().union(*have.values())}
        self.assertEqual({b: g for b, g in gaps.items() if g}, NO_REQUESTS)

    def test_latest_letters_have_descriptions(self):
        d = rows_from_page(page_path(LATEST))
        self.assertTrue((d["Letter Request"] != "").all())
        self.assertTrue((d["Letter Response"] != "").all())

    def test_omb_answers(self):
        """Which of OMB's two answers a page shows, and that every year has the second one."""
        same = "OMB supports the agency's position as follows: Further study is needed."
        for e, a, want in (("Funds are uncertain.", "", ""), (same, "Further study is needed.", "a"),
                           ("In the Executive Budget.", "In the Adopted Budget.", "a"), ("", "Funded.", "a"),
                           ("Funds are uncertain.", "This request has already been funded.", "b"),
                           ("Funds are uncertain.", "For more information, please contact the agency.", "e")):
            self.assertEqual(omb_shown(e, a), want, (e, a))
        self.assertEqual(omb_latest("Funds are uncertain.", "Funded."), "Funded.")
        self.assertEqual(omb_latest("Funds are uncertain.", "For more information, please contact the agency."),
                         "Funds are uncertain.")
        for fy in YEARS:
            d = rows_from_page(page_path(fy))
            answered = d["OMB Executive Response"] != ""
            self.assertGreater((d["OMB Adopted Response"][answered] != "").mean(), 0.97, fy)

    def test_followup_labels(self):
        """Every request has a next step, and the page's is the one its label gives."""
        from shared import add_followup
        for fy in YEARS:
            with self.subTest(fy=fy):
                d = rows_from_page(page_path(fy))
                self.assertTrue((d["Follow-up"] != "").all())
                new, unlabeled = add_followup(d)
                self.assertLess(unlabeled, 0.02 * len(d))       # a page's text has lost some control characters
                known = new["Follow-up Why"] != "No response published."
                self.assertGreater((new["Follow-up"] == d["Follow-up"])[known].mean(), 0.98)

    def test_committees(self):
        """Every request on every page has a committee of the eight, and a business agency's
        requests for the latest year are mostly with the committee for business."""
        for fy in YEARS:
            d = rows_from_page(page_path(fy))
            self.assertLessEqual({c for cs in d["Committees"] for c in cs.split("|")}, COMMITTEES, fy)
            sbs = d[d["Agency"] == "Small Business Services"]["Committees"].str.split("|").str[0]
            self.assertGreater((sbs == "Small Business and Local Economy").mean(), 0.8, fy)

    def test_form_committees(self):
        form = load_form_committees(LATEST)
        d = rows_from_page(page_path(LATEST))
        d = d[d["Board"] == "QCB2"]
        self.assertEqual(set(form), set(d["Label ID"]))
        for i, c in zip(d["Label ID"], d["Committees"]):
            self.assertEqual(c.split("|"), form[i])

    def test_topic_labels(self):
        known, labels = {t[0] for t in TOPICS}, {r["id"]: r["topic"] for r in table("topic_labels.csv")}
        self.assertLessEqual(set(labels.values()), known)
        for fy in YEARS:
            missing = set(rows_from_page(page_path(fy))["Label ID"]) - set(labels)
            self.assertFalse(missing, f"FY{fy} requests without a topic: {sorted(missing)[:5]}")

    def test_council_members(self):
        rows = table("contacts/council_members.csv")
        self.assertEqual(sorted(int(r["council_district"]) for r in rows), list(range(1, 52)))
        for r in rows:
            self.assertRegex(r["email"], r"^[\w.+-]+@council\.nyc\.gov$")
        boards = {r["board"] for r in table("contacts/board_council_districts.csv")}
        self.assertEqual(len(boards), 59)

    def test_offices(self):
        for name in ("agency_contacts.csv", "borough_presidents.csv"):
            for r in table("contacts/" + name):
                with self.subTest(office=r["office"], person=r["person"]):
                    if r["email"]:
                        self.assertRegex(r["email"], r"^[\w.+-]+@[\w-]+(\.[\w-]+)+$")
                    self.assertTrue(r["source_url"].startswith("http"))
                    self.assertIn(r.get("requests", ""), ("", "Capital", "Expense"))
                    self.assertIn(r["borough"], ("", "Manhattan", "Bronx", "Brooklyn", "Queens", "Staten Island"))
                    for b in filter(None, r.get("boards", "").split("|")):
                        self.assertRegex(b, BOARD)

    def test_search_files(self):
        d = os.path.join(ROOT, "stories")
        with open(os.path.join(d, "search-index.json"), encoding="utf-8") as f:
            index = json.load(f)
        self.assertEqual(len(index["boards"]), 59)
        for code in index["boards"]:
            with open(os.path.join(d, f"search-{code}.json"), encoding="utf-8") as f:
                entries = json.load(f)
            self.assertTrue(entries and all(mask < 1 << len(index["sy"]) for mask, _ in entries), code)

    def test_planner_agrees_with_statements(self):
        from shared import statement_issues
        with open(os.path.join(ROOT, "plan", "planner.json"), encoding="utf-8") as f:
            boards = json.load(f)["boards"]
        with open(os.path.join(PIPELINE, "narratives.json"), encoding="utf-8") as f:
            narratives = json.load(f)
        for code, b in boards.items():
            self.assertEqual(b["statementIssues"], statement_issues(narratives, code), code)

    def test_planner_year_links(self):
        """Every request a planner year links to is on that year's page, under that board."""
        with open(os.path.join(ROOT, "plan", "planner.json"), encoding="utf-8") as f:
            plan = json.load(f)
        have = {}
        for fy in YEARS:
            d = rows_from_page(page_path(fy))
            have[fy] = set(zip(d["Board"], d["Tracking Code"]))
        for code, b in plan["boards"].items():
            for need, n in b["needs"].items():
                self.assertEqual(set(n["codes"]), (set(n["yearsRequested"]) | set(n["yearsMentioned"])) - {LATEST}, f"{code} {need}")
                for fy, codes in n["codes"].items():
                    self.assertEqual([c for c in codes if (code, c) not in have[fy]], [], f"{code} {need} FY{fy}")

    def test_summary_links(self):
        """The filter behind each of the summary's answers keeps as many requests as the summary counts."""
        with open(os.path.join(ROOT, "summary", "index.html"), encoding="utf-8") as f:
            data = json.loads(re.search(r"var D = (\{.*?\});\n", f.read()).group(1))
        stance = {"support": "Support", "oppose": "Oppose", "neutral": "Neutral/Unclear"}
        for fy in YEARS:
            y, d = data["data"][fy], rows_from_page(page_path(fy))
            text = d["Agency Response"].map(lambda s: re.sub(r"\s+", " ", s.lower()))
            silent = [b[0] for b in y["boards"] if b[4].get("none") == b[3]]          # left out of the "neutral" links
            got = {k: text.str.startswith(v) for k, v in data["opening"].items()} if y["mode"] == "six" else {
                k: (d["Agency Stance (MZ added)"] == v) & ~(d["Board"].isin(silent) if k == "neutral" else False) for k, v in stance.items()}
            for k, kept in got.items():
                for column, rows, at in (("Agency", y["agencies"], 2), ("Board", y["boards"], 4)):
                    n = d[kept][column].value_counts()
                    self.assertEqual({r[0]: r[at].get(k, 0) for r in rows}, {r[0]: int(n.get(r[0], 0)) for r in rows}, f"FY{fy} {k} by {column}")

    def test_planner_needs_without_requests(self):
        """A need shown as a possible gap is not the subject of a request's title."""
        with open(os.path.join(ROOT, "plan", "planner.json"), encoding="utf-8") as f:
            plan = json.load(f)
        titles = {}
        for board, title in zip(*(rows_from_page(page_path(LATEST))[c] for c in ("Board", "Title"))):
            titles.setdefault(board, []).append(title)
        for n in plan["needs"]:
            for code, b in plan["boards"].items():
                if not b["needs"][n["id"]]["requests"]:
                    self.assertEqual([t for t in titles.get(code, []) if re.search(n["pattern"], t, re.I)], [], f"{code} {n['id']}")


if __name__ == "__main__":
    unittest.main()
