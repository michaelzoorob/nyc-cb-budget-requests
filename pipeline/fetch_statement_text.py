#!/usr/bin/env python3
"""Download every Statement of Community District Needs (FY2008 on) from DCP's GitHub
repo and keep its text, for the phrase trends on the stories page.

    fetch_statement_text.py INVENTORY.json [DATA_DIR] [--workers N] [--tmp DIR]

INVENTORY.json lists the repo's PDFs ({pre, fy, name, path} per file). Text goes to
DATA_DIR/statement_text/FY<year>_<code>.txt (default DATA_DIR ~/Downloads), pages
separated by form feeds. Pages without a usable text layer (older Statements are often
scans, and FY2012's fonts turn text into symbols) are read with Tesseract. Each PDF is deleted once its text is saved, so the run needs
little disk. A file already converted is skipped. Per-file page, word and OCR counts go
to statement_text/text_stats.json.
"""
import json
import os
import re
import subprocess
import sys
import tempfile
import urllib.parse
import urllib.request
from concurrent.futures import ThreadPoolExecutor

INV = json.load(open(sys.argv[1]))
DATA = sys.argv[2] if len(sys.argv) > 2 and not sys.argv[2].startswith("--") else os.path.expanduser("~/Downloads")
WORKERS = int(sys.argv[sys.argv.index("--workers") + 1]) if "--workers" in sys.argv else 6
TMP = sys.argv[sys.argv.index("--tmp") + 1] if "--tmp" in sys.argv else None   # where each PDF briefly lives
OUT = os.path.join(DATA, "statement_text")
RAW = "https://raw.githubusercontent.com/NYCPlanning/labs-cd-needs-statements/master/"
os.makedirs(OUT, exist_ok=True)
ENV = dict(os.environ, OMP_THREAD_LIMIT="1")        # one core per Tesseract run


def code_of(f):
    m = re.search(r"_([A-Z]{2})-?(\d{1,2})\.pdf$", f["name"], re.I)
    return f"{m.group(1).upper()}{int(m.group(2)):02d}" if m else None


COMMON = {"the", "and", "of", "to", "in", "is", "for", "a", "that", "with", "on", "are", "be", "by", "this", "as", "at", "we"}


def garbled(page):
    """A text layer that is not English (FY2012's fonts map glyphs to symbols). Census
    and request tables lack common words too, but they are letters and digits."""
    chars = [c for c in page if not c.isspace()]
    if len(chars) < 60:
        return False
    alnum = sum(c.isalnum() for c in chars) / len(chars)
    w = re.findall(r"[a-z]+", page.lower())
    rare = len(w) >= 40 and sum(x in COMMON for x in w) < 0.02 * len(w)
    return alnum < 0.6 or (rare and alnum < 0.85)


def convert(f):
    code = code_of(f)
    if not code:
        return f["name"], "bad name", None
    txt = os.path.join(OUT, f"FY{f['fy']}_{code}.txt")
    if os.path.exists(txt) and os.path.getsize(txt) > 0:
        return f["name"], "cached", None
    with tempfile.TemporaryDirectory(dir=TMP) as tmp:
        pdf = os.path.join(tmp, "s.pdf")
        try:
            url = RAW + urllib.parse.quote(f["path"])
            data = urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "research"}), timeout=180).read()
            open(pdf, "wb").write(data)
        except Exception as e:
            return f["name"], f"download failed: {e}", None
        r = subprocess.run(["pdftotext", "-layout", pdf, "-"], capture_output=True, text=True, errors="replace")
        pages = r.stdout.split("\f")
        if pages and not pages[-1].strip():
            pages = pages[:-1]
        ocr = 0
        for i, p in enumerate(pages):
            if len(p.split()) >= 15 and not garbled(p):
                continue
            # A page with (almost) no text layer: read its image.
            base = os.path.join(tmp, f"p{i}")
            subprocess.run(["pdftoppm", "-r", "200", "-gray", "-f", str(i + 1), "-l", str(i + 1), "-singlefile", pdf, base],
                           capture_output=True)
            img = base + ".pgm"
            if os.path.exists(img):
                t = subprocess.run(["tesseract", img, "stdout", "--psm", "3", "-l", "eng"], capture_output=True, text=True,
                                   errors="replace", env=ENV).stdout
                if len(t.split()) > len(p.split()):
                    pages[i] = t
                    ocr += 1
                os.remove(img)
        open(txt, "w").write("\f".join(pages))
        return f["name"], "ok", {"code": code, "fy": f["fy"], "pages": len(pages), "ocr": ocr,
                                 "words": sum(len(p.split()) for p in pages)}


if __name__ == "__main__":
    stats_path = os.path.join(OUT, "text_stats.json")
    stats = json.load(open(stats_path)) if os.path.exists(stats_path) else {}
    todo = [f for f in INV if f["fy"] < 2026]       # FY2026 on are already cached by build_all_boards.py
    done = 0
    with ThreadPoolExecutor(WORKERS) as ex:
        for name, status, st in ex.map(convert, todo):
            done += 1
            if st:
                stats[f"FY{st['fy']}_{st['code']}"] = st
            if status not in ("ok", "cached"):
                print("PROBLEM", name, status, flush=True)
            if done % 25 == 0:
                json.dump(stats, open(stats_path, "w"))
                print(f"{done}/{len(todo)}", flush=True)
    json.dump(stats, open(stats_path, "w"))
    print("finished", done, file=sys.stderr)
