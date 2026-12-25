"""The text behind the stories page's phrase trends, as the page loads it. A search reads
every board's Statements only for the whole city, so each board has a file of its own.

stories/search-index.json     boards, years, and each year's filed boards, words and requests
stories/search-<BOARD>.json   [[bit mask of Statement years, sentence], ...]
stories/search-requests.json  [[board, [year index per request], explanation], ...]
"""
import json
import os


def write_search(out_dir, data):
    """data as build_ngram.py gathers it: S = [board, mask, sentence], R = [board, years, text]."""
    os.makedirs(out_dir, exist_ok=True)

    def dump(name, x):
        with open(os.path.join(out_dir, "search-" + name + ".json"), "w", encoding="utf-8") as f:
            json.dump(x, f, ensure_ascii=False, separators=(",", ":"))

    per = {i: [] for i in range(len(data["boards"]))}
    for b, mask, text in data["S"]:
        per[b].append([mask, text])
    dump("index", {k: v for k, v in data.items() if k not in ("S", "R")})
    for i, code in enumerate(data["boards"]):
        dump(code, per[i])
    dump("requests", data["R"])
