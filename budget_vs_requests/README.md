# Budget requests vs the adopted budget

This folder compares community boards' budget requests with the City's adopted budget, agency by agency, for FY2020 to FY2027. It holds the code and data behind the Substack post "What Do Community Boards Ask the City to Fund?". `data/facts.json` has every number the post cites.

## How to run

Run these from this folder, in order. Each step writes the files the next one reads.

1. `python3 pull_budget.py` pulls the adopted expense budget, HPD's payments to NYCHA, and the capital commitment plan from NYC Open Data, and writes `data/expense_by_agency.csv`, `data/nycha_payments.csv`, and `data/capital_plan_by_project_type.csv`. It stops without writing anything if a year's total does not match the Comptroller's report on that adopted budget.
2. `python3 requests_table.py [DATA_DIR]` writes `data/requests.csv.gz`, one row per request with its agency group, category, and topic. It reads the same per-year request CSVs and Register files as `pipeline/build_stories.py` (default `~/Downloads`) and the topic labels in `pipeline/topic_labels.csv`.
3. `python3 analysis.py` writes `data/budget_vs_requests_by_year.csv`, each agency group's share of requests and of the budget in each year.
4. `python3 facts.py` writes `data/facts.json`.
5. `python3 charts.py` writes the four charts in `charts/`.

## Sources

| Data | Dataset | Version used |
|---|---|---|
| Expense budget | OMB, [Expense Budget Funding - All Source](https://data.cityofnewyork.us/d/39g5-gbp3) (39g5-gbp3) | The June publication before each fiscal year (the adopted budget), financial plan columns |
| HPD payments to NYCHA | OMB, [Expense Budget](https://data.cityofnewyork.us/d/mwzb-yiwb) (mwzb-yiwb), HPD object 770 | Same June publications |
| Capital | OMB, [Capital Commitment Plan](https://data.cityofnewyork.us/d/2cmn-uidm) (2cmn-uidm) | The September plan of each fiscal year, commitments planned for that year |
| Requests | The Register of Community Board Budget Requests, as compiled for the app (see `pipeline/`) | FY2020 to FY2027, 29,428 requests |

The publication dates are in `pull_budget.py` (`ADOPTION_PUB` and `CCP_PUB`).

## Definitions

- **Expense budget.** All funds, net of intra-city funds (money one City agency pays another), so each dollar counts once. Each year's total matches the Comptroller's report on the adopted budget. FY2027 matches after a $400 million City-funds adjustment in OMB's June 2026 plan that no agency carries, which the agency shares leave out.
- **Capital plan.** The commitments the September Capital Commitment Plan schedules for its own fiscal year, before the citywide reserve for unattained commitments. OMB codes the plan by project type, and `pull_budget.py` maps project types to agencies with the Agency Index in OMB's FY2027 September plan.
- **Agency groups.** `requests_table.py` combines the Department of Education with the School Construction Authority, the three public library systems, and the Economic Development Corporation with Small Business Services, since EDC's City money runs through SBS.
- **Central costs.** Pensions (agency 095), debt service (099), and the Miscellaneous budget (098), which holds fringe benefits for most agencies and the City's MTA subsidies. Boards cannot request any of them.
- **NYCHA and the MTA.** Neither is a City agency. NYCHA's share counts HPD's payments to NYCHA (expense) and project type HA (capital), and HPD's own shares leave both out. The MTA is compared on capital only (OMB department 998).

## Caveats

- Requests do not carry dollar amounts, so a request for a park bench counts the same as a request for a new school. The shares show where boards direct their requests.
- The Department of Education carries its own fringe benefits, while most agencies' fringe benefits sit in the Miscellaneous budget. That raises Education's share relative to agencies like the police.
- Most of EDC's spending sits outside the City's expense budget, so the expense comparison leaves out Small Business + EDC. Its capital projects are in the capital plan.
- Topics come from an AI model (Claude); see `label_topics/` for the method and a blind check (94% agreement on a random sample of 200 requests).
