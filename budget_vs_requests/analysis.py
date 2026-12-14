"""Each agency group's share of community board requests and of the City's adopted budget, FY2020-FY2027.

    analysis.py

Reads data/requests.csv.gz (requests_table.py) and the budget files from pull_budget.py, and writes
data/budget_vs_requests_by_year.csv, one row per fiscal year and agency group:
  req_share, cap_req_share, exp_req_share   share of all, capital and expense requests (%)
  exp_share       share of the adopted expense budget, all funds net of intra-city funds (%)
  exp_share_city  share of the adopted budget's City funds (%)
  exp_share_ex_central  share of the expense budget without pensions, debt service and Miscellaneous (%)
  cap_share       share of the year's September Capital Commitment Plan (%)
HPD's expense budget leaves out its payments to NYCHA (object 770), which count for NYCHA; HPD's
capital leaves out NYCHA's project type (HA). The MTA is compared on capital only (department 998).
"""
import os

import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
D = os.path.join(HERE, "data")
r = pd.read_csv(os.path.join(D, "requests.csv.gz"), dtype=str)
r["fy"] = r.fy.astype(int)
e = pd.read_csv(os.path.join(D, "expense_by_agency.csv"), dtype={"agency_number": str})
p = pd.read_csv(os.path.join(D, "capital_plan_by_project_type.csv"), dtype={"agency_number": str, "expense_agency_number": str})
nycha = pd.read_csv(os.path.join(D, "nycha_payments.csv")).set_index("fy").hpd_payments_to_nycha
AG = {"Parks": ["846"], "Transportation": ["841"], "Education (DOE + SCA)": ["040"], "Police": ["056"], "Sanitation": ["827"],
      "Environmental Protection": ["826"], "Health & Mental Hygiene": ["816"], "Aging": ["125"], "Housing Preservation (HPD)": ["806"],
      "Small Business + EDC": ["801"], "Public libraries": ["035", "037", "038", "039"], "Youth & Community Development": ["260"],
      "Fire": ["057"], "Social Services (HRA)": ["069"], "Homeless Services": ["071"], "Cultural Affairs": ["126"], "City Planning": ["030"],
      "Health + Hospitals": ["819"], "Children's Services": ["068"], "Citywide Admin. Services": ["856"], "Buildings": ["810"],
      "MTA / NYC Transit": [], "NYCHA": []}
CENTRAL = ["095", "098", "099"]   # pensions, Miscellaneous (fringe benefits for most agencies), debt service
rows = []
for fy in range(2020, 2028):
    rf, ef, pf = r[r.fy == fy], e[e.fy == fy], p[p.fy == fy]
    tot_e, tot_city, tot_c = ef.all_funds_net_intra_city.sum(), ef.city_funds.sum(), pf.amount.sum()
    tot_e_x = ef[~ef.agency_number.isin(CENTRAL)].all_funds_net_intra_city.sum()
    for g, ags in AG.items():
        exp = ef[ef.agency_number.isin(ags)].all_funds_net_intra_city.sum()
        city = ef[ef.agency_number.isin(ags)].city_funds.sum()
        cap = pf[pf.expense_agency_number.isin(ags) & (pf.project_type != "HA")].amount.sum()
        if g == "Housing Preservation (HPD)":
            exp -= nycha[fy]
        if g == "NYCHA":
            exp, city, cap = nycha[fy], np.nan, pf[pf.project_type == "HA"].amount.sum()
        if g == "MTA / NYC Transit":
            exp, city, cap = np.nan, np.nan, pf[pf.agency_number == "998"].amount.sum()
        rg = rf[rf.group == g]
        rows.append(dict(fy=fy, group=g, requests=len(rg), req_share=100 * len(rg) / len(rf),
                         cap_req_share=100 * (rg.type == "Capital").sum() / (rf.type == "Capital").sum(),
                         exp_req_share=100 * (rg.type == "Expense").sum() / (rf.type == "Expense").sum(),
                         expense_budget=exp, exp_share=100 * exp / tot_e, exp_share_city=100 * city / tot_city,
                         exp_share_ex_central=100 * exp / tot_e_x, capital_plan=cap, cap_share=100 * cap / tot_c))
    central = ef[ef.agency_number.isin(CENTRAL)]
    rows.append(dict(fy=fy, group="Pensions, debt service and central costs", requests=0, req_share=0.0, cap_req_share=0.0, exp_req_share=0.0,
                     expense_budget=tot_e - tot_e_x, exp_share=100 * (tot_e - tot_e_x) / tot_e, exp_share_city=100 * central.city_funds.sum() / tot_city,
                     exp_share_ex_central=np.nan, capital_plan=0.0, cap_share=0.0))
t = pd.DataFrame(rows)
t["ratio_all"] = t.req_share / t.exp_share
t["ratio_exp"] = t.exp_req_share / t.exp_share
t["ratio_cap"] = t.cap_req_share / t.cap_share
t.to_csv(os.path.join(D, "budget_vs_requests_by_year.csv"), index=False)
print(t[t.fy == 2027].set_index("group")[["req_share", "exp_share", "cap_req_share", "cap_share"]].round(2).head(8).to_string())
