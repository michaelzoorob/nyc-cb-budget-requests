# Budget requests vs the adopted budget

This folder compares community boards' budget requests with the City's adopted budget, agency by agency, for FY2020 to FY2027. It holds the code and data behind the Substack post "What Do Community Boards Ask the City to Fund?". `data/facts.json` has every number the post cites.

## How to run

Run these from this folder, in order. Each step writes the files the next one reads.

1. `python3 pull_budget.py` pulls the adopted expense budget, HPD's payments to NYCHA, OMB's allocation of central costs to agencies, the adopted fringe benefits total, and the capital commitment plan from NYC Open Data. It writes `data/expense_by_agency.csv`, `data/nycha_payments.csv`, `data/central_cost_allocation.csv`, `data/fringe_benefits_adopted.csv`, and `data/capital_plan_by_project_type.csv`. It stops without writing anything if a year's total does not match the Comptroller's report on that adopted budget.
2. `python3 requests_table.py [DATA_DIR]` writes `data/requests.csv.gz`, one row per request with its agency group, category, and topic. It reads the same per-year request CSVs and Register files as `pipeline/build_stories.py` (default `~/Downloads`) and the topic labels in `pipeline/topic_labels.csv`.
3. `python3 analysis.py` writes `data/budget_vs_requests_by_year.csv`, each agency group's share of requests and of the budget in each year.
4. `python3 facts.py` writes `data/facts.json`.
5. `python3 charts.py` writes the four charts in `charts/`.

## Sources

| Data | Dataset | Version used |
|---|---|---|
| Expense budget | OMB, [Expense Budget Funding - All Source](https://data.cityofnewyork.us/d/39g5-gbp3) (39g5-gbp3) | The June publication before each fiscal year (the adopted budget), financial plan columns |
| HPD payments to NYCHA | OMB, [Expense Budget](https://data.cityofnewyork.us/d/mwzb-yiwb) (mwzb-yiwb), HPD object 770 | Same June publications |
| Central costs by agency | OMB, [Additional Costs Allocation](https://data.cityofnewyork.us/d/u42g-qjaj) (u42g-qjaj) | The Executive Budget allocation for FY2022 to FY2027, the forecast for FY2021, and actuals for FY2020 (the dataset does not have an adopted version) |
| Capital | OMB, [Capital Commitment Plan](https://data.cityofnewyork.us/d/2cmn-uidm) (2cmn-uidm) | The September plan of each fiscal year, commitments planned for that year |
| Requests | The Register of Community Board Budget Requests, as compiled for the app (see `pipeline/`) | FY2020 to FY2027, 29,428 requests |

The publication dates are in `pull_budget.py` (`ADOPTION_PUB` and `CCP_PUB`).

## Definitions

- **Expense budget.** All funds, net of intra-city funds (money one City agency pays another), so each dollar counts once. Each year's total matches the Comptroller's report on the adopted budget. FY2027 matches after a $400 million City-funds adjustment in OMB's June 2026 plan that no agency carries, which the agency shares leave out.
- **Capital plan.** The commitments the September Capital Commitment Plan schedules for its own fiscal year, before the citywide reserve for unattained commitments. OMB codes the plan by project type, and `pull_budget.py` maps project types to agencies with the Agency Index in OMB's FY2027 September plan.
- **Agency groups.** `requests_table.py` combines the Department of Education with the School Construction Authority, the three public library systems, and the Economic Development Corporation with Small Business Services, since EDC's City money runs through SBS.
- **Central costs.** The City budgets pensions (agency 095), debt service (099), and most agencies' fringe benefits (the FRINGE BENEFITS unit of the Miscellaneous budget, 098) centrally. `analysis.py` gives each agency its share of each one, using OMB's Additional Costs Allocation, scaled to the adopted totals so that the shares still add up to the adopted budget (`exp_full_share`). For the police in FY2027, that adds $6.0 billion to a $6.3 billion budget. What OMB leaves unallocated, mostly the Miscellaneous budget's reserves and MTA subsidies, is the row "Unallocated citywide costs" (4.8% of FY2027). `exp_share` is the agency's own budget without central costs.
- **NYCHA and the MTA.** Neither is a City agency. NYCHA's share counts HPD's payments to NYCHA (expense) and project type HA (capital), and HPD's own shares leave both out. The MTA is compared on capital only (OMB department 998).

## Caveats

- Requests do not carry dollar amounts, so a request for a park bench counts the same as a request for a new school. The shares show where boards direct their requests.
- OMB's allocation comes from the Executive Budget (or, for FY2020 and FY2021, from a forecast and actuals), and its debt service is gross of the prepayments that shrink some adopted years. Applying its shares to the adopted totals keeps each year consistent with the adopted budget. Agencies' shares of pensions and fringe benefits barely move between OMB's versions for the same year. Debt service moves more (Education's share of FY2023 debt service ranged from 29% to 37% across versions).
- Most of EDC's spending sits outside the City's expense budget, so the expense comparison leaves out Small Business + EDC. Its capital projects are in the capital plan.
- Topics come from an AI model (Claude); see `label_topics/` for the method and a blind check (94% agreement on a random sample of 200 requests).
