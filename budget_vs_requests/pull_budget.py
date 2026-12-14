"""Pull the City's adopted budget by agency, FY2020-FY2027, from NYC Open Data and write data/*.csv.

    pull_budget.py

Expense: OMB's "Expense Budget Funding - All Source" (39g5-gbp3). The publication each June, before
the fiscal year starts, is the adopted budget (its financial_plan columns), summed by agency and
funding source. Each year's total net of intra-city funds, and its City-funds total, must match the
Comptroller's report on that adopted budget, or nothing is written.

NYCHA: HPD pays the Housing Authority through object 770 "Pay to NYC Housing Authority" in OMB's
"Expense Budget" (mwzb-yiwb), same publications.

Central costs: the City budgets pensions (agency 095), fringe benefits (the FRINGE BENEFITS unit of
the Miscellaneous budget, 098) and debt service (099) centrally. OMB's "Additional Costs Allocation"
(u42g-qjaj) splits each of them among the agencies they serve. It has no adopted version, so each
year uses its Executive budget allocation, or the forecast (FY2021) or actuals (FY2020) where the
dataset starts later. analysis.py applies those shares to the adopted totals.

Capital: OMB's "Capital Commitment Plan" (2cmn-uidm), the September plan of each fiscal year.
year1_amt (thousands of dollars) is the commitments planned for that year, before the citywide
reserve for unattained commitments. Project types map to agencies by the Agency Index in OMB's
FY2027 September Capital Commitment Plan.
"""
import csv
import json
import os
import sys
import time
import urllib.parse
import urllib.request
from collections import defaultdict

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "data")

ADOPTION_PUB = {2020: "20190619", 2021: "20200630", 2022: "20210630", 2023: "20220614",
                2024: "20230630", 2025: "20240630", 2026: "20250630", 2027: "20260630"}
CCP_PUB = {2020: "20191025", 2021: "20201123", 2022: "20211022", 2023: "20220912",
           2024: "20230928", 2025: "20240930", 2026: "20250930", 2027: "20260928"}
# Comptroller, "Comments on New York City's Fiscal Year 20XX Adopted Budget", Table 1 ($ millions):
# total net of intra-city funds, and City funds.
PUBLISHED = {2020: (92772, 68543), 2021: (88192, 63745), 2022: (98723, 67323), 2023: (101124, 73323),
             2024: (107115, 76942), 2025: (112432, 83203), 2026: (115907, 87527), 2027: (125842, 95696)}
# A City-funds "Prior Payable Adjustment" in OMB's June 2026 plan that no agency carries ($ millions).
UNASSIGNED = {2027: -400.0}
FUNDS = {"total_financial_plan_amount": "all_funds", "city_funds_financial_plan_amount": "city_funds",
         "intra_city_sales_funds_financial_plan_amount": "intra_city_funds"}
CAP_MAP = {  # project type -> (department number, department, matching expense agency)
    "AG": ("125", "DEPARTMENT FOR THE AGING", "125"), "ED": ("801", "SMALL BUSINESS SERVICES (ECONOMIC DEVELOPMENT, INCL. EDC)", "801"),
    "CS": ("068", "ADMIN FOR CHILDREN'S SERVICES", "068"), "HN": ("042", "CITY UNIVERSITY OF NEW YORK", "042"),
    "CO": ("856", "CITYWIDE ADMIN SERVICES", "856"), "PU": ("856", "CITYWIDE ADMIN SERVICES", "856"),
    "PW": ("856", "CITYWIDE ADMIN SERVICES", "856"), "RE": ("856", "CITYWIDE ADMIN SERVICES", "856"),
    "C": ("072", "CORRECTION", "072"), "PV": ("126", "CULTURAL AFFAIRS", "126"), "DP": ("858", "TECHNOLOGY AND INNOVATION", "858"),
    "E": ("040", "EDUCATION (SCHOOL CONSTRUCTION AUTHORITY)", "040"), "EP": ("826", "ENVIRONMENTAL PROTECTION", "826"),
    "SE": ("826", "ENVIRONMENTAL PROTECTION", "826"), "WM": ("826", "ENVIRONMENTAL PROTECTION", "826"),
    "WP": ("826", "ENVIRONMENTAL PROTECTION", "826"), "W": ("826", "ENVIRONMENTAL PROTECTION", "826"),
    "F": ("057", "FIRE", "057"), "HL": ("816", "HEALTH AND MENTAL HYGIENE", "816"), "HO": ("819", "HEALTH AND HOSPITALS", "819"),
    "HH": ("071", "HOMELESS SERVICES", "071"), "HA": ("806", "HOUSING AUTHORITY (NYCHA), FILED UNDER HPD", "806"),
    "HD": ("806", "HOUSING PRESERVATION AND DEVELOPMENT", "806"), "HR": ("096", "HUMAN RESOURCES ADMINISTRATION", "069"),
    "L": ("035", "NEW YORK RESEARCH LIBRARIES", "035"), "LB": ("038", "BROOKLYN PUBLIC LIBRARY", "038"),
    "LN": ("037", "NEW YORK PUBLIC LIBRARY", "037"), "LQ": ("039", "QUEENS BOROUGH PUBLIC LIBRARY", "039"),
    "P": ("846", "PARKS AND RECREATION", "846"), "PO": ("056", "POLICE", "056"), "S": ("827", "SANITATION", "827"),
    "T": ("998", "TRANSIT AUTHORITY (MTA)", ""), "MT": ("998", "TRANSIT AUTHORITY (MTA)", ""), "ST": ("998", "TRANSIT AUTHORITY (MTA)", ""),
    "HB": ("841", "TRANSPORTATION", "841"), "BR": ("841", "TRANSPORTATION", "841"), "TD": ("841", "TRANSPORTATION", "841"),
    "FA": ("841", "TRANSPORTATION", "841"), "HW": ("841", "TRANSPORTATION", "841"), "TF": ("841", "TRANSPORTATION", "841"),
}


def get(dataset, params):
    url = f"https://data.cityofnewyork.us/resource/{dataset}.json?" + urllib.parse.urlencode(params)
    for attempt in range(4):
        try:
            with urllib.request.urlopen(url, timeout=300) as r:
                return json.loads(r.read().decode("utf-8"))
        except Exception as e:  # retry transient errors
            print("retry", attempt, e, file=sys.stderr)
            time.sleep(3 * (attempt + 1))
    raise SystemExit("failed: " + url)


def write(name, header, rows):
    with open(os.path.join(OUT, name), "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(header)
        w.writerows(rows)
    print("wrote", name, len(rows), "rows", file=sys.stderr)


def expense():
    rows = []
    for fy, pub in ADOPTION_PUB.items():
        sel = ",".join(f"sum({k}) as {v}" for k, v in FUNDS.items())
        data = get("39g5-gbp3", {"$select": f"agency_number,agency_name,{sel}", "$where": f"publication_date='{pub}' AND fiscal_year={fy}",
                                 "$group": "agency_number,agency_name", "$order": "agency_number", "$limit": 5000})
        agg, names = defaultdict(lambda: defaultdict(float)), {}
        for r in data:
            k = r["agency_number"].zfill(3)
            names.setdefault(k, r["agency_name"])
            for v in FUNDS.values():
                agg[k][v] += float(r.get(v) or 0)
        net = sum(a["all_funds"] - a["intra_city_funds"] for a in agg.values()) / 1e6 + UNASSIGNED.get(fy, 0)
        city = sum(a["city_funds"] for a in agg.values()) / 1e6 + UNASSIGNED.get(fy, 0)
        assert abs(net - PUBLISHED[fy][0]) < 1 and abs(city - PUBLISHED[fy][1]) < 1, (fy, net, city, PUBLISHED[fy])
        print(f"FY{fy} adopted ${net:,.1f}M net of intra-city (Comptroller ${PUBLISHED[fy][0]:,}M), City funds ${city:,.1f}M", file=sys.stderr)
        for k in sorted(agg):
            a = agg[k]
            rows.append([fy, k, names[k], round(a["all_funds"]), round(a["city_funds"]), round(a["intra_city_funds"]),
                         round(a["all_funds"] - a["intra_city_funds"]), f"39g5-gbp3 publication_date={pub}"])
    write("expense_by_agency.csv", ["fy", "agency_number", "agency_name", "all_funds", "city_funds", "intra_city_funds",
                                    "all_funds_net_intra_city", "source"], rows)


def nycha():
    rows = []
    for fy, pub in ADOPTION_PUB.items():
        data = get("mwzb-yiwb", {"$select": "agency_number,sum(financial_plan_amount) as adopted",
                                 "$where": f"publication_date='{pub}' AND fiscal_year={fy} AND object_code='770'",
                                 "$group": "agency_number", "$limit": 5000})
        amt = sum(float(r["adopted"]) for r in data if r["agency_number"].zfill(3) == "806")
        rows.append([fy, round(amt), f"mwzb-yiwb publication_date={pub}, HPD object 770"])
    write("nycha_payments.csv", ["fy", "hpd_payments_to_nycha", "source"], rows)


def central_costs():
    """OMB's allocation of pensions, fringe benefits and debt service to agencies, and the adopted fringe total."""
    data = get("u42g-qjaj", {"$select": "pub_dt,act_pln,fisc_yr,agy_cd,agy_nm,cst_cat,sum(ttl_amt) as thousands",
                             "$group": "pub_dt,act_pln,fisc_yr,agy_cd,agy_nm,cst_cat", "$limit": 50000})
    rows = []
    for fy in ADOPTION_PUB:
        mine = [r for r in data if int(r["fisc_yr"]) == fy]
        version = next(v for v in ("Executive", "Forecast", "Actual") if any(r["act_pln"] == v for r in mine))
        pub = max(r["pub_dt"] for r in mine if r["act_pln"] == version)
        for r in sorted((r for r in mine if r["act_pln"] == version and r["pub_dt"] == pub), key=lambda r: (r["cst_cat"], r["agy_cd"])):
            rows.append([fy, version, pub, r["agy_cd"].zfill(3), r["agy_nm"], r["cst_cat"], round(float(r["thousands"]) * 1000)])
        print(f"FY{fy} central-cost allocation: {version} {pub}", file=sys.stderr)
    write("central_cost_allocation.csv", ["fy", "version", "pub_dt", "agency_number", "agency_name", "category", "amount"], rows)
    rows = []
    for fy, pub in ADOPTION_PUB.items():
        r = get("39g5-gbp3", {"$select": "sum(total_financial_plan_amount) as all_funds,sum(intra_city_sales_funds_financial_plan_amount) as intra_city",
                              "$where": f"publication_date='{pub}' AND fiscal_year={fy} AND agency_number='098' AND unit_appropriation_name='FRINGE BENEFITS'"})[0]
        a, ic = float(r["all_funds"]), float(r.get("intra_city") or 0)
        rows.append([fy, round(a), round(ic), round(a - ic), f"39g5-gbp3 publication_date={pub}, agency 098 unit FRINGE BENEFITS"])
    write("fringe_benefits_adopted.csv", ["fy", "all_funds", "intra_city_funds", "all_funds_net_intra_city", "source"], rows)


def capital():
    rows = []
    for fy, pub in CCP_PUB.items():
        data = get("2cmn-uidm", {"$select": "projtype,projtype_desc,funding,sum(year1_amt) as amount_thousands", "$where": f"pub_date={pub}",
                                 "$group": "projtype,projtype_desc,funding", "$order": "projtype,funding", "$limit": 5000})
        per = defaultdict(lambda: {"amount": 0.0, "city": 0.0, "names": set()})
        for r in data:
            pt = r["projtype"].strip()
            v = float(r.get("amount_thousands") or 0) * 1000
            per[pt]["amount"] += v
            per[pt]["city"] += v if r.get("funding") == "CITY" else 0
            per[pt]["names"].add((r.get("projtype_desc") or "").strip())
        print(f"FY{fy} capital commitment plan ${sum(p['amount'] for p in per.values()) / 1e9:,.2f}B", file=sys.stderr)
        for pt in sorted(per):
            an, aname, exp_an = CAP_MAP[pt]
            p = per[pt]
            rows.append([fy, pt, " / ".join(sorted(p["names"])), an, aname, exp_an, round(p["amount"]), round(p["city"]), f"2cmn-uidm pub_date={pub}"])
    write("capital_plan_by_project_type.csv", ["fy", "project_type", "project_type_name", "agency_number", "agency_name",
                                               "expense_agency_number", "amount", "city_amount", "source"], rows)


if __name__ == "__main__":
    os.makedirs(OUT, exist_ok=True)
    expense()
    nycha()
    central_costs()
    capital()
