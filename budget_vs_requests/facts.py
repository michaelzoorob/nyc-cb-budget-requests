"""Every number the Substack post cites, computed from the tables in data/. Writes data/facts.json.

    facts.py

Reads data/requests.csv.gz, data/budget_vs_requests_by_year.csv, the budget files, the repeat counts
in stories/fy2027.json (years each FY2027 request was made, FY2020-FY2027) and topic names from
pipeline/topics.py.
"""
import json
import os
import sys

import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(HERE)
D = os.path.join(HERE, "data")
sys.path.insert(0, os.path.join(REPO, "pipeline"))
from topics import TOPICS  # noqa: E402

name = {t[0]: t[1] for t in TOPICS}
t = pd.read_csv(os.path.join(D, "budget_vs_requests_by_year.csv"))
d = pd.read_csv(os.path.join(D, "requests.csv.gz"), dtype=str)
d["fy"] = d.fy.astype(int)
e = pd.read_csv(os.path.join(D, "expense_by_agency.csv"), dtype={"agency_number": str})
c = pd.read_csv(os.path.join(D, "capital_plan_by_project_type.csv"), dtype={"agency_number": str})
F = {}
k = t[t.fy == 2027].set_index("group")
g27 = d[d.fy == 2027]
F["requests_fy2027"] = len(g27)
F["requests_range"] = [int(x) for x in d.groupby("fy").size().agg(["min", "max"])]
F["boards"] = int(g27.board.nunique())
F["median_per_board"] = int(g27.groupby("board").size().median())
F["min_max_per_board"] = [int(x) for x in g27.groupby("board").size().agg(["min", "max"])]
F["capital_share_fy2027"] = round(100 * (g27.type == "Capital").mean(), 1)
PARK = "Reconstruct or upgrade a park or amenity (i.e. playground, outdoor athletic field)"
F["top_category_n"] = int((g27.category == PARK).sum())
F["top_category_boards"] = int(g27[g27.category == PARK].board.nunique())
F["top_category_first_every_year"] = bool(all(d[d.fy == fy].category.value_counts().index[0] == PARK for fy in range(2020, 2028)))
F["top_category_range"] = [int(x) for x in d[d.category == PARK].groupby("fy").size().agg(["min", "max"])]
tn = g27.topic.map(name)
for top in ("Park repairs and upgrades", "Street reconstruction and repair", "Trash collection and cleanliness",
            "Traffic and pedestrian safety", "Flooding and sewers"):
    F["topic:" + top] = dict(n=int((tn == top).sum()), share=round(100 * (tn == top).mean(), 1), boards=int(g27[tn == top].board.nunique()))
F["catch_all_share"] = round(100 * g27.category.str.startswith("Other").mean())
top_agency = g27.groupby("board").group.agg(lambda x: x.value_counts().index[0])
F["boards_top_agency_parks"] = int((top_agency == "Parks").sum())
F["boards_top_agency_dot"] = int((top_agency == "Transportation").sum())
Y = json.load(open(os.path.join(REPO, "stories", "fy2027.json")))
yrs = pd.Series([q[4] for q in Y["requests"]])
F["repeat_share"] = round(100 * (yrs >= 2).mean())
F["every_year_n"] = int((yrs == 8).sum())
F["every_year_share"] = round(100 * (yrs == 8).mean())
ag = pd.Series([Y["agencies"][q[6]] for q in Y["requests"]])
gmap = dict(zip(d.agency, d.group))
rep = pd.DataFrame({"group": ag.map(gmap).fillna("All other"), "years": yrs})
by = rep.groupby("group").years.agg(["size", lambda x: 100 * (x >= 2).mean()]).sort_values("size", ascending=False).head(14)
F["repeat_share_range_14_largest_groups"] = [round(by.iloc[:, 1].min()), round(by.iloc[:, 1].max())]


def r_(v):
    return None if pd.isna(v) else round(float(v), 1 if abs(v) >= 1 else 2)


for grp in k.index:
    F["fy2027:" + grp] = {col: r_(k.loc[grp, col]) for col in ("req_share", "exp_share", "exp_full_share", "exp_req_share", "cap_req_share", "cap_share")}
hs = k.loc[["Social Services (HRA)", "Homeless Services"]].sum()
F["fy2027:Social services (HRA + DHS)"] = dict(req_share=round(hs.req_share, 1), exp_share=round(hs.exp_share, 1), exp_full_share=round(hs.exp_full_share, 1),
                                                exp_req_share=round(hs.exp_req_share, 1))
edu_social = ["Education (DOE + SCA)", "Social Services (HRA)", "Homeless Services"]
F["edu_social_exp_full_share"] = round(k.loc[edu_social, "exp_full_share"].sum(), 1)
F["edu_social_req_share"] = round(k.loc[edu_social, "req_share"].sum(), 1)
F["parks_dot_exp_full_share"] = round(k.loc[["Parks", "Transportation"], "exp_full_share"].sum(), 1)
F["police_own_bn"] = round(k.loc["Police", "expense_budget"] / 1e9, 1)
F["police_central_costs_bn"] = round((k.loc["Police", "expense_full"] - k.loc["Police", "expense_budget"]) / 1e9, 1)
F["police_full_bn"] = round(k.loc["Police", "expense_full"] / 1e9, 1)
F["unallocated_share_fy2027"] = round(k.loc["Unallocated citywide costs", "exp_full_share"], 1)
F["central_costs_share_fy2027"] = round(k.loc["Pensions, debt service and central costs", "exp_share"], 1)
F["parks_dot_req_share"] = round(k.loc[["Parks", "Transportation"], "req_share"].sum(), 1)
F["parks_dot_cap_req_share"] = round(k.loc[["Parks", "Transportation"], "cap_req_share"].sum(), 1)
F["parks_dot_exp_share"] = round(k.loc[["Parks", "Transportation"], "exp_share"].sum(), 1)
F["parks_dot_cap_share"] = round(k.loc[["Parks", "Transportation"], "cap_share"].sum(), 1)
big = ["Education (DOE + SCA)", "Social Services (HRA)", "Homeless Services", "Pensions, debt service and central costs"]
F["edu_social_central_exp_share"] = round(k.loc[big, "exp_share"].sum(), 1)
F["edu_social_central_req_share"] = round(k.loc[big, "req_share"].sum(), 1)
F["groups_req_share_spread_over_2_points"] = sorted(t.groupby("group").req_share.agg(lambda x: x.max() - x.min()).loc[lambda s: s > 2].index)
tot = e.groupby("fy").all_funds_net_intra_city.sum()
F["budget_total_bn"] = {int(fy): round(v / 1e9, 1) for fy, v in tot.items()}
pk = e[e.agency_number == "846"].set_index("fy").all_funds_net_intra_city
F["parks_expense_m"] = {2020: round(pk[2020] / 1e6), 2027: round(pk[2027] / 1e6)}
F["parks_expense_growth_pct"] = round(100 * (pk[2027] / pk[2020] - 1))
F["budget_growth_pct"] = round(100 * (tot[2027] / tot[2020] - 1))
plan = c.groupby("fy").amount.sum()
F["capital_plan_bn"] = {2020: round(plan[2020] / 1e9, 1), 2027: round(plan[2027] / 1e9, 1)}
cor = c[c.agency_number == "072"].groupby("fy").amount.sum()
F["correction_cap_share_fy2027"] = round(100 * cor.get(2027, 0) / plan[2027], 1)
F["correction_capital_bn"] = {2020: round(cor.get(2020, 0) / 1e9, 1), 2027: round(cor.get(2027, 0) / 1e9, 1)}
for grp in ("Parks", "Housing Preservation (HPD)", "Environmental Protection", "Education (DOE + SCA)", "Police", "Transportation"):
    s = t[t.group == grp].set_index("fy")
    F["trend:" + grp] = {col: {2020: round(float(s.loc[2020, col]), 1), 2027: round(float(s.loc[2027, col]), 1),
                              "min": round(float(s[col].min()), 1), "max": round(float(s[col].max()), 1)}
                        for col in ("req_share", "exp_share", "exp_full_share", "cap_req_share", "cap_share")}
pf_ = t[t.group == "Parks"].set_index("fy").expense_full
F["parks_full_m"] = {2020: round(pf_[2020] / 1e6), 2027: round(pf_[2027] / 1e6)}
F["parks_full_growth_pct"] = round(100 * (pf_[2027] / pf_[2020] - 1))
cp = t.pivot(index="fy", columns="group", values="capital_plan")
F["parks_capital_m"] = {2020: round(cp.loc[2020, "Parks"] / 1e6), 2027: round(cp.loc[2027, "Parks"] / 1e6)}
F["hpd_capital_m"] = {2020: round(cp.loc[2020, "Housing Preservation (HPD)"] / 1e6), 2027: round(cp.loc[2027, "Housing Preservation (HPD)"] / 1e6)}
grow = plan[2027] - plan[2020]
hd_dep = sum(cp.loc[2027, g] - cp.loc[2020, g] for g in ("Housing Preservation (HPD)", "Environmental Protection"))
F["hpd_dep_share_of_capital_growth_pct"] = round(100 * hd_dep / grow)
F["expense_requests_fy2027"] = int((g27.type == "Expense").sum())
F["capital_requests_fy2027"] = int((g27.type == "Capital").sum())
json.dump(F, open(os.path.join(D, "facts.json"), "w"), indent=1)
print(len(F), "facts written", file=sys.stderr)
