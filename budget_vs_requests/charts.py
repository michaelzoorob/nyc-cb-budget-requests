"""The four charts in the Substack post, as static PNGs in charts/.

    charts.py

Reads data/requests.csv.gz, data/budget_vs_requests_by_year.csv, the expense and capital files from
pull_budget.py, and topic names from pipeline/topics.py. Colors follow a colorblind-checked categorical
palette in a fixed order: each agency keeps its color across charts, and the topic chart groups topics
under their agency so that neighboring colors are always adjacent palette slots.
"""
import os
import sys

import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
D, OUT = os.path.join(HERE, "data"), os.path.join(HERE, "charts")
sys.path.insert(0, os.path.join(os.path.dirname(HERE), "pipeline"))
from topics import TOPICS  # noqa: E402
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.path import Path
from matplotlib.patches import PathPatch
INK, INK2, GRID, BASE, SURF = "#191919", "#666666", "#e7e7e7", "#c2c2c2", "#ffffff"
BLUE, ORANGE, GRAY = "#257de0", "#f47230", "#c9c9c9"
SLOTS = ["#257de0", "#f47230", "#00b894", "#f2a600", "#ee7fac", "#008a17", "#6a4ce2", "#ec4647"]
def px_to_x(ax, px):
    ax.figure.canvas.draw(); (a, b) = ax.get_xlim(); return px * (b - a) / ax.get_window_extent().width
plt.rcParams.update({"font.family": ["Arial", "DejaVu Sans"], "font.size": 10, "text.color": INK,
                     "axes.edgecolor": BASE, "axes.labelcolor": INK2, "xtick.color": INK2, "ytick.color": INK, "figure.facecolor": SURF, "axes.facecolor": SURF})
def rounded_hbar(ax, y, x0, x1, h, color, r_px=5, round_end=True):
    """A horizontal bar square at the baseline (x0) with rounded corners at the data end (x1)."""
    fig = ax.figure; fig.canvas.draw()
    bb = ax.get_window_extent(); (a, b), (c, d) = ax.get_xlim(), ax.get_ylim()
    rx, ry = r_px * abs(b - a) / bb.width, r_px * abs(d - c) / bb.height
    rx = min(rx, abs(x1 - x0) / 2); ry = min(ry, h / 2); k = 0.5523
    if not round_end: rx = ry = 0.0
    y0, y1 = y - h / 2, y + h / 2
    v = [(x0, y0), (x1 - rx, y0), (x1 - rx + k * rx, y0), (x1, y0 + ry - k * ry), (x1, y0 + ry), (x1, y1 - ry),
         (x1, y1 - ry + k * ry), (x1 - rx + k * rx, y1), (x1 - rx, y1), (x0, y1), (x0, y0)]
    codes = [Path.MOVETO, Path.LINETO, Path.CURVE4, Path.CURVE4, Path.CURVE4, Path.LINETO, Path.CURVE4, Path.CURVE4, Path.CURVE4, Path.LINETO, Path.CLOSEPOLY]
    ax.add_patch(PathPatch(Path(v, codes), facecolor=color, edgecolor="none", zorder=3))
def header(fig, title, sub, source):
    fig.text(0.012, 0.975, title, fontsize=14, fontweight="bold", color=INK, va="top")
    fig.text(0.012, 0.915, sub, fontsize=10, color=INK2, va="top")
    fig.text(0.012, 0.02, source, fontsize=8, color=INK2, va="bottom")
AGENCY_COLOR = {"Parks": "#257de0", "Transportation": "#f47230", "Sanitation": "#00b894", "Environmental Protection": "#f2a600",
                "Aging": "#ee7fac", "Education (DOE + SCA)": "#008a17", "Housing Preservation (HPD)": "#6a4ce2", "Police": "#ec4647"}
OTHER = "#b3b3b3"
SHORT = {"Environmental Protection": "Environmental Protection", "Housing Preservation (HPD)": "Housing (HPD)", "Education (DOE + SCA)": "Education (DOE + SCA)",
         "Small Business + EDC": "Small Business + EDC", "Health & Mental Hygiene": "Health (DOHMH)", "Social services (HRA + DHS)": "Social services (HRA + DHS)",
         "Pensions, debt service and central costs": "Pensions, debt service, central costs", "Unallocated citywide costs": "Reserves, MTA subsidies, other", "MTA / NYC Transit": "MTA (City capital)", "NYCHA": "NYCHA (City capital)",
         "Correction": "Correction", "Health + Hospitals": "Health + Hospitals", "Citywide Admin. Services": "Citywide Admin. Services"}
def butterfly(rows, left_title, right_title, title, sub, source, path, xmax=34):
    """rows: list of (group, left value, right value), top to bottom. Left bars grow leftward from the center labels."""
    n = len(rows)
    fig = plt.figure(figsize=(9, 0.42 * n + 2.1), dpi=200)
    top = 1 - 1.35 / (0.42 * n + 2.1); bot = 0.55 / (0.42 * n + 2.1)
    axl = fig.add_axes([0.03, bot, 0.33, top - bot]); axr = fig.add_axes([0.64, bot, 0.33, top - bot])
    for ax in (axl, axr):
        ax.set_ylim(-0.6, n - 0.4); ax.set_xlim(0, xmax); ax.set_xticks([]); ax.set_yticks([])
        for sp in ax.spines.values(): sp.set_visible(False)
    axl.invert_xaxis()
    for i, (grp, lv, rv) in enumerate(rows):
        y = n - 1 - i; col = AGENCY_COLOR.get(grp, OTHER)
        if lv > 0: rounded_hbar(axl, y, 0, lv, 0.6, col)
        if rv > 0: rounded_hbar(axr, y, 0, rv, 0.6, col)
        fmt = lambda v: "0%" if v == 0 else (f"{v:.1f}%" if v >= 1 else f"{v:.2f}%".replace("0.", "0.", 1))
        axl.text(lv + 0.5, y, fmt(lv), ha="right", va="center", fontsize=9, color=INK)
        axr.text(rv + 0.5, y, fmt(rv), ha="left", va="center", fontsize=9, color=INK)
        fig.text(0.5, axl.transData.transform((0, y))[1] / fig.bbox.height, SHORT.get(grp, grp), ha="center", va="center", fontsize=9.5, color=INK, fontweight="bold" if grp in AGENCY_COLOR else "normal")
    for ax, ttl, ha, x in ((axl, left_title, "right", 0.36), (axr, right_title, "left", 0.64)):
        fig.text(x, top + 0.012, ttl, ha=ha, va="bottom", fontsize=10, color=INK2)
    axl.plot([0, 0], [-0.5, n - 0.5], color=BASE, lw=1); axr.plot([0, 0], [-0.5, n - 0.5], color=BASE, lw=1)
    fig.text(0.012, 1 - 0.18 / (0.42 * n + 2.1), title, fontsize=14, fontweight="bold", color=INK, va="top")
    fig.text(0.012, 1 - 0.52 / (0.42 * n + 2.1), sub, fontsize=9.5, color=INK2, va="top")
    fig.text(0.012, 0.12 / (0.42 * n + 2.1), source, fontsize=8, color=INK2, va="bottom")
    fig.savefig(path, dpi=200)

REQ = pd.read_csv(os.path.join(D, "requests.csv.gz"), dtype=str)
REQ["fy"] = REQ.fy.astype(int)
T = pd.read_csv(os.path.join(D, "budget_vs_requests_by_year.csv"))
CAP = pd.read_csv(os.path.join(D, "capital_plan_by_project_type.csv"), dtype={"agency_number": str})
EXP_TOT = pd.read_csv(os.path.join(D, "expense_by_agency.csv")).groupby("fy").all_funds_net_intra_city.sum()
os.makedirs(OUT, exist_ok=True)

# ---- 1. Top ten topics, grouped and colored by agency ----------------------------------------------
name = {t[0]: t[1] for t in TOPICS}
SHORT_T = {"Police officers, precincts and equipment": "Police officers and precincts"}
SHORT_A = {"Environmental Protection": "Env. Protection", "Housing Preservation (HPD)": "Housing (HPD)", "Education (DOE + SCA)": "Education"}
g = REQ[REQ.fy == 2027].assign(tname=lambda x: x.topic.map(name)); N = len(g)
rows = []
for t, n in g.tname.value_counts().head(10).items():
    s = g[g.tname == t].group.value_counts()
    rows.append(dict(topic=t, main=s.index[0], total=100 * n / N, main_share=100 * s.iloc[0] / N))
df = pd.DataFrame(rows)
order = df.groupby("main").total.sum().sort_values(ascending=False).index.tolist()
assert len(order) <= 8, order
color = {a: SLOTS[i] for i, a in enumerate(order)}
fig = plt.figure(figsize=(9, 5.9), dpi=200)
ax = fig.add_axes([0.50, 0.08, 0.44, 0.72])
pos, ys, groups = 0.0, [], []
for a in order:
    sub = df[df.main == a].sort_values("total", ascending=False); top_y = pos
    for _, r in sub.iterrows(): ys.append((pos, r)); pos -= 1
    groups.append((a, top_y, pos + 1)); pos -= 0.5
ax.set_xlim(0, 14.5); ax.set_ylim(pos + 0.5 - 0.1, 0.6)
gap = px_to_x(ax, 2)
labels = []
for y, r in ys:
    other = r.total - r.main_share
    if other > px_to_x(ax, 4):
        rounded_hbar(ax, y, 0, r.main_share, 0.62, color[r.main], round_end=False)
        rounded_hbar(ax, y, r.main_share + gap, r.total, 0.62, GRAY)
    else:
        rounded_hbar(ax, y, 0, r.total, 0.62, color[r.main])
    ax.text(r.total + 0.18, y, f"{r.total:.1f}%", va="center", fontsize=9.5, color=INK)
    labels.append(ax.text(-0.012, y, SHORT_T.get(r.topic, r.topic), transform=ax.get_yaxis_transform(), ha="right", va="center", fontsize=10, color=INK))
ax.set_yticks([]); ax.set_xticks([])
for sp in ("top", "right", "bottom"): ax.spines[sp].set_visible(False)
ax.spines["left"].set_color(BASE)
from matplotlib.transforms import blended_transform_factory
fig.canvas.draw(); R = fig.canvas.get_renderer(); W = fig.bbox.width
left_px = min(t.get_window_extent(R).x0 for t in labels)
bx, nx = (left_px - 16) / W, (left_px - 26) / W
tr = blended_transform_factory(fig.transFigure, ax.transData)
names = []
for a, y0, y1 in groups:
    ax.plot([bx, bx], [y0 + 0.3, y1 - 0.3], transform=tr, color=color[a], lw=2.5, solid_capstyle="round", clip_on=False)
    names.append(ax.text(nx, (y0 + y1) / 2, SHORT_A.get(a, a), transform=tr, ha="right", va="center", fontsize=10, fontweight="bold", color=INK))
fig.canvas.draw()
assert min(t.get_window_extent(R).x0 for t in names) > 0, "agency names run off the left edge"
header(fig, "Park repairs top what community boards ask for",
       f"Share of all {N:,} FY2027 budget requests, for the top 10 of 50 topics. Each topic sits under the agency that\ngets most of its requests. Gray is the part of a topic sent to other agencies.",
       "Source: community board budget requests, FY2027 (NYC DCP and OMB). Topics assigned by Claude; a blind second labeling agreed on 94% of a sample.")
fig.savefig(os.path.join(OUT, "1_top_topics_fy2027.png"), dpi=200)

# ---- 2 and 3. FY2027 butterflies: share of requests vs share of the money -----------------------
k = T[T.fy == 2027].set_index("group")
g = REQ[REQ.fy == 2027]
n_exp, n_cap = int((g.type == "Expense").sum()), int((g.type == "Capital").sum())
k.loc["Social services (HRA + DHS)"] = k.loc[["Social Services (HRA)", "Homeless Services"]].sum()
c = CAP[CAP.fy == 2027]
exp_bn = EXP_TOT[2027] / 1e9; cap_bn = c.amount.sum() / 1e9
k.loc["Correction", ["cap_req_share", "cap_share"]] = [0.0, 100 * c[c.agency_number == "072"].amount.sum() / c.amount.sum()]
EXP = ["Parks", "Aging", "Transportation", "Public libraries", "Sanitation", "Housing Preservation (HPD)", "Health & Mental Hygiene",
       "Environmental Protection", "Police", "Fire", "Social services (HRA + DHS)", "Education (DOE + SCA)", "Unallocated citywide costs"]
rows = sorted([(gr, float(k.loc[gr, "exp_req_share"]), float(k.loc[gr, "exp_full_share"])) for gr in EXP], key=lambda r: -(r[1] / r[2]) if r[1] else 0)
butterfly(rows, "Share of expense requests", "Share of the expense budget",
          "Parks and streets draw a far bigger share of requests than of the expense budget",
          f"FY2027. Left, each agency's share of the {n_exp:,} expense requests. Right, its share of the ${exp_bn:.0f} billion adopted expense budget,\ncounting the pensions, fringe benefits, and debt service the City budgets centrally for it, as OMB allocates them.\nAgencies run from most to least requested relative to their budget share.",
          "Sources: community board budget requests (NYC DCP and OMB); OMB adopted expense budget and Additional Costs Allocation (NYC Open Data).",
          os.path.join(OUT, "2_expense_fy2027.png"), xmax=40)
CAP = ["Parks", "Police", "Public libraries", "Transportation", "Sanitation", "Fire", "MTA / NYC Transit", "NYCHA", "Small Business + EDC",
       "Education (DOE + SCA)", "Environmental Protection", "Housing Preservation (HPD)", "Health + Hospitals", "Correction"]
rows = sorted([(gr, float(k.loc[gr, "cap_req_share"]), float(k.loc[gr, "cap_share"])) for gr in CAP], key=lambda r: -(r[1] / r[2]) if r[1] else 0)
butterfly(rows, "Share of capital requests", "Share of the capital commitment plan",
          "Parks and streets also draw a bigger share of capital requests than of the capital plan",
          f"FY2027. Left, each agency's share of the {n_cap:,} capital requests. Right, its share of the ${cap_bn:.1f} billion in commitments the City\nplanned for FY2027. Agencies run from most to least requested relative to their share of the plan.",
          "Sources: community board budget requests (NYC DCP and OMB); OMB Capital Commitment Plan, September 2026 (NYC Open Data).",
          os.path.join(OUT, "3_capital_fy2027.png"))

# ---- 4. Capital trends, one agency per panel ---------------------------------------------------
P = ["Parks", "Transportation", "Environmental Protection", "Education (DOE + SCA)", "Housing Preservation (HPD)"]
NAME = {"Education (DOE + SCA)": "Education (DOE + SCA)", "Housing Preservation (HPD)": "Housing (HPD)"}
fig = plt.figure(figsize=(9, 6.2), dpi=200)
W, H, X0, Y0, GX, GY = 0.27, 0.30, 0.07, 0.10, 0.045, 0.12
cells = [(0, 1), (1, 1), (2, 1), (0, 0), (1, 0)]
for (cx, cy), grp in zip(cells, P):
    ax = fig.add_axes([X0 + cx * (W + GX), Y0 + cy * (H + GY), W, H])
    s = T[T.group == grp].set_index("fy").sort_index()
    ax.set_ylim(0, 33); ax.set_xlim(2019.6, 2027.4)
    for yv in (0, 10, 20, 30): ax.axhline(yv, color=GRID, lw=0.8, zorder=0)
    ax.set_yticks([0, 10, 20, 30]); ax.set_yticklabels(["0%", "10%", "20%", "30%"] if cx == 0 else [], fontsize=8.5, color=INK2)
    ax.set_xticks([2020, 2027]); ax.set_xticklabels(["FY2020", "FY2027"], fontsize=8.5, color=INK2)
    ax.tick_params(length=0); ax.tick_params(axis="y", pad=7)
    for lbl, ha in zip(ax.get_xticklabels(), ("left", "right")): lbl.set_ha(ha)
    for sp in ax.spines.values(): sp.set_visible(False)
    col = AGENCY_COLOR[grp]
    xs = np.arange(2023.3, 2027.01, 0.05)
    dense = [np.interp(xs, s.index, s[cn]) for cn in ("cap_share", "cap_req_share")]
    taken = []
    for colname, c_, lab in (("cap_share", INK2, "Plan"), ("cap_req_share", col, "Requests")):
        ax.plot(s.index, s[colname], color=c_, lw=2, solid_capstyle="round", solid_joinstyle="round", zorder=3)
        ax.scatter([2027], [s.loc[2027, colname]], s=22, color=c_, zorder=4, edgecolors=SURF, linewidths=1.2)
        y = s.loc[2027, colname]; h = 2.3
        def clear(lo, hi):
            return all(((v < lo - 0.4) | (v > hi + 0.4)).all() for v in dense) and all(hi < a or lo > b for a, b in taken)
        cands = [b for off in (1.2, 2.5, 4.0, 5.5, 7.0, 8.5) for b in ((y + off, y + off + h), (y - off - h, y - off)) if b[0] > 0.3 and b[1] < 32.5]
        lo, hi = next((b for b in cands if clear(*b)), cands[0])
        taken.append((lo, hi))
        ax.text(2027.0, lo, f"{lab} {y:.1f}%", ha="right", va="bottom", fontsize=8.5, color=INK)
    ax.text(2019.6, 35.0, NAME.get(grp, grp), fontsize=10.5, fontweight="bold", color=INK, va="bottom")
lx = X0 + 2 * (W + GX); ly = Y0 + H * 0.35
fig.text(lx, ly + 0.11, "How to read each panel", fontsize=9.5, fontweight="bold", color=INK)
fig.add_artist(plt.Line2D([lx, lx + 0.03], [ly + 0.07, ly + 0.07], color=AGENCY_COLOR["Parks"], lw=2, transform=fig.transFigure))
fig.text(lx + 0.04, ly + 0.07, "Share of capital requests,\nin the agency's color", fontsize=9, color=INK, va="center")
fig.add_artist(plt.Line2D([lx, lx + 0.03], [ly - 0.02, ly - 0.02], color=INK2, lw=2, transform=fig.transFigure))
fig.text(lx + 0.04, ly - 0.02, "Share of the capital\ncommitment plan", fontsize=9, color=INK, va="center")
header(fig, "Boards' capital requests barely moved while the capital plan shifted toward housing and water",
       "Each agency's share of all capital requests and of the City's capital commitment plan, FY2020 to FY2027.",
       "Sources: community board budget requests (NYC DCP and OMB); OMB Capital Commitment Plans, September of each fiscal year (NYC Open Data).")
fig.savefig(os.path.join(OUT, "4_capital_trends.png"), dpi=200)
