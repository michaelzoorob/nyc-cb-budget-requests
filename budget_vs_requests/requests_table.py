"""Every community board budget request, FY2020-FY2027, with its agency group, category and topic.

    requests_table.py [DATA_DIR]

Reads the per-year request CSVs and Register files in DATA_DIR (default ~/Downloads), as
pipeline/build_stories.py does, and the topic labels in pipeline/topic_labels.csv. Writes
data/requests.csv.gz, which analysis.py, facts.py and charts.py read.

Agency groups combine the Department of Education with the School Construction Authority (most
school building requests went to SCA from FY2026), the three public library systems, and the
Economic Development Corporation with Small Business Services (EDC's City money runs through SBS).
"""
import os
import sys

import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(HERE)
sys.path.insert(0, os.path.join(REPO, "label_topics"))
from prepare import load_year  # noqa: E402

DATA = sys.argv[1] if len(sys.argv) > 1 else os.path.expanduser("~/Downloads")
GROUP = {
    "Department of Parks & Recreation": "Parks", "Department of Transportation": "Transportation",
    "Department of Education": "Education (DOE + SCA)", "School Construction Authority": "Education (DOE + SCA)",
    "Department of Sanitation": "Sanitation", "Police Department": "Police",
    "Department of Environmental Protection": "Environmental Protection", "Housing Preservation & Development": "Housing Preservation (HPD)",
    "Department for the Aging": "Aging", "Dept. of Health & Mental Hygiene": "Health & Mental Hygiene",
    "MTA / NYC Transit": "MTA / NYC Transit", "Youth & Community Development": "Youth & Community Development",
    "NYC Housing Authority": "NYCHA", "Fire Department": "Fire",
    "Economic Development Corporation": "Small Business + EDC", "Small Business Services": "Small Business + EDC",
    "New York Public Library": "Public libraries", "Brooklyn Public Library": "Public libraries", "Queens Public Library": "Public libraries",
    "Human Resources Administration": "Social Services (HRA)", "Department of Homeless Services": "Homeless Services",
    "Department of Buildings": "Buildings", "Department of Cultural Affairs": "Cultural Affairs",
    "Department of City Planning": "City Planning", "Office of Management & Budget": "Management & Budget",
    "NYC Health + Hospitals": "Health + Hospitals", "Administration for Children's Services": "Children's Services",
    "Department of Citywide Administrative Services": "Citywide Admin. Services",
}

frames = []
for fy in range(2020, 2028):
    d = load_year(DATA, fy)
    cat = d["request"].str.strip()
    frames.append(pd.DataFrame({"fy": fy, "board": d["Board"], "agency": d["Agency"], "type": d["Type"],
                                "category": cat.where(cat != "", d["Title"]), "label_id": d["Label ID"]}))
r = pd.concat(frames, ignore_index=True)
r["group"] = r.agency.map(GROUP).fillna("All other")
labels = pd.read_csv(os.path.join(REPO, "pipeline", "topic_labels.csv"), dtype=str)[["id", "topic"]]
r = r.merge(labels, left_on="label_id", right_on="id", how="left").drop(columns="id")
assert r.topic.notna().all(), "requests without a topic label"
r.to_csv(os.path.join(HERE, "data", "requests.csv.gz"), index=False)
print(len(r), "requests by year:", r.groupby("fy").size().to_dict(), file=sys.stderr)
