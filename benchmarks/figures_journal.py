"""Figures for the journal version of the DataRanger paper.

Every number is read from the result files in results/ (and, for the real-feed timeline,
from the incident file written by benchmarks/real_feed/03_gate.py).

Usage: python benchmarks/figures_journal.py RESULTS_DIR REAL_FEED_INCIDENTS OUT_DIR
"""
import gzip
import json
import sys
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import matplotlib.ticker as mt
import pandas as pd
from matplotlib.patches import FancyBboxPatch

R = Path(sys.argv[1])
FEED = Path(sys.argv[2])
OUT = Path(sys.argv[3]); OUT.mkdir(parents=True, exist_ok=True)

plt.rcParams.update({
    "font.family": "serif", "font.serif": ["STIXGeneral", "DejaVu Serif"], "mathtext.fontset": "stix",
    "font.size": 8, "axes.titlesize": 8, "axes.labelsize": 8, "xtick.labelsize": 7, "ytick.labelsize": 7,
    "legend.fontsize": 7, "axes.spines.top": False, "axes.spines.right": False, "axes.linewidth": 0.6,
    "xtick.major.width": 0.6, "ytick.major.width": 0.6, "axes.edgecolor": "#666666",
    "xtick.color": "#444444", "ytick.color": "#444444", "pdf.fonttype": 42, "lines.linewidth": 1.4,
})
INK, MUTED, GRID = "#191919", "#666666", "#e3e3e3"
BLUE, ORANGE, AQUA, RED, VIOLET = "#257de0", "#f47230", "#00b894", "#ec4647", "#6a4ce2"
GREY = "#9a9a9a"
COL1, COL2 = 3.5, 7.16  # IEEE column and text widths, inches
pct = mt.FuncFormatter(lambda v, _: f"{v:g}")


def save(fig, name):
    fig.savefig(OUT / name, bbox_inches="tight", pad_inches=0.02)
    plt.close(fig)


def grid(ax, axis="y"):
    ax.grid(axis=axis, color=GRID, lw=0.5)
    ax.set_axisbelow(True)


# ---------------------------------------------------------------------------
# 1. Architecture: trust boundary, evidence, memory and the labeling loop
# ---------------------------------------------------------------------------
def box(ax, x, y, w, h, title, sub, fc="#f4f4f2", ec=INK, lw=0.7, bold=True):
    ax.add_patch(FancyBboxPatch((x, y), w, h, boxstyle="round,pad=0.02,rounding_size=0.12", fc=fc, ec=ec, lw=lw))
    ax.text(x + w / 2, y + h * 0.74, title, ha="center", va="center", fontsize=8, weight="bold" if bold else None, color=INK)
    if sub:
        ax.text(x + w / 2, y + h * 0.33, sub, ha="center", va="center", fontsize=6.0, color="#444444", linespacing=1.15)


def arrow(ax, a, b, col=INK, lw=0.8, style="-|>", ls="-", rad=0.0):
    ax.annotate("", xy=b, xytext=a, arrowprops=dict(arrowstyle=style, lw=lw, color=col, ls=ls,
                                                    shrinkA=0, shrinkB=0, connectionstyle=f"arc3,rad={rad}"))


fig, ax = plt.subplots(figsize=(COL2, 2.95))
ax.set_xlim(0, 20); ax.set_ylim(0, 8.0); ax.axis("off")
ax.add_patch(FancyBboxPatch((3.5, 2.55), 3.5, 3.45, boxstyle="round,pad=0.02,rounding_size=0.2",
                            fc="#fff4ec", ec=ORANGE, lw=0.8, ls=(0, (4, 2))))
ax.text(5.25, 5.62, "untrusted: may be wrong", ha="center", fontsize=6.3, color="#a4461a", style="italic")
ax.add_patch(FancyBboxPatch((7.25, 2.55), 7.05, 3.45, boxstyle="round,pad=0.02,rounding_size=0.2",
                            fc="#eef4fd", ec=BLUE, lw=0.8, ls=(0, (4, 2))))
ax.text(10.77, 5.62, "deterministic: decides what reaches the table", ha="center", fontsize=6.3, color="#1b5aa6", style="italic")
Y, H = 2.85, 2.35
box(ax, 0.2, Y, 3.0, H, "Detect", "SQL checks, robust\nstatistics, schema and\nreconciliation monitors")
box(ax, 3.7, Y, 3.1, H, "Propose", "fix templates, or a\nlanguage model picking\none template (JSON)")
box(ax, 7.45, Y, 3.0, H, "Verify", "apply to a copy;\ninvariants, and gap\nto control totals $\\rho$")
box(ax, 10.85, Y, 3.25, H, "Gate", "choose smallest $\\rho$;\napply only if tier is\nauto and $\\rho \\leq \\hat\\lambda$",
    fc="#dbe7fb", ec=BLUE, lw=1.0)
box(ax, 14.9, Y + 1.15, 4.9, 1.25, "Apply as new version", "written beside the old partition", fc="#e6f6ef", ec="#0f7a55")
box(ax, 14.9, Y - 0.45, 4.9, 1.25, "Escalate to a person", "console shows every tested fix", fc="#fdeee6", ec="#c2551f")
mid = Y + H / 2
arrow(ax, (3.2, mid), (3.7, mid)); arrow(ax, (6.8, mid), (7.45, mid)); arrow(ax, (10.45, mid), (10.85, mid))
arrow(ax, (14.1, mid + 0.3), (14.9, Y + 1.75), col="#0f7a55")
arrow(ax, (14.1, mid - 0.3), (14.9, Y + 0.2), col="#c2551f")
ax.add_patch(FancyBboxPatch((2.6, 6.65), 12.4, 0.95, boxstyle="round,pad=0.02,rounding_size=0.12", fc="white", ec=MUTED, lw=0.6))
ax.text(8.8, 7.12, "Source of record: control totals per day and segment, which the proposer cannot alter",
        ha="center", va="center", fontsize=6.3, color=INK)
ax.plot([1.7, 2.6], [7.12, 7.12], color=MUTED, lw=0.6)
arrow(ax, (1.7, 7.12), (1.7, Y + H), col=MUTED, lw=0.6)
arrow(ax, (8.95, 6.65), (8.95, Y + H), col=MUTED, lw=0.6)
ax.text(1.85, 6.1, "reconciliation\nmonitor", fontsize=5.8, color=MUTED, va="center")
ax.text(9.1, 6.3, "evidence", fontsize=5.8, color=MUTED, va="center")
box(ax, 7.45, 0.15, 3.6, 1.65, "Repair memory", "signatures, novelty guard,\nblocklist of wrong fixes")
box(ax, 11.4, 0.15, 3.1, 1.65, "Calibration", "Learn-then-Test\non a labeled cohort")
box(ax, 14.9, 0.15, 4.9, 1.65, "Labeled cohort", "random incidents or tables,\nadjudicated in full")
arrow(ax, (14.9, 0.97), (14.5, 0.97))
arrow(ax, (12.95, 1.8), (12.95, Y), col=BLUE)
ax.text(13.1, 2.25, "$\\hat\\lambda$", fontsize=8, color=BLUE)
arrow(ax, (9.25, 1.8), (11.3, Y), col=MUTED, lw=0.6)
arrow(ax, (17.35, Y - 0.45), (17.35, 1.8), col=MUTED, lw=0.6, ls=(0, (3, 2)))
ax.text(17.5, 2.12, "decisions logged", fontsize=5.8, color=MUTED, va="center")
save(fig, "fig_arch.pdf")


# ---------------------------------------------------------------------------
# 2. Worked example: two real incidents from the benchmark, with every candidate's evidence
# ---------------------------------------------------------------------------
def find(kind, pred):
    with gzip.open(R / "repair_records.jsonl.gz", "rt") as f:
        for line in f:
            r = json.loads(line)
            if r.get("kinds") == [kind] and pred(r):
                return r
    raise SystemExit(f"no {kind} record")


vd = find("versioned_duplicates", lambda r: r["seed"] == 1 and r["size"] == "small")
pr = find("volume_spike", lambda r: r["size"] == "small" and r["candidates"][0]["residual"] < 1e-9
          and any(c["tier"] == "escalate" for c in r["candidates"]))
cs = json.load(open(R / "cluster_summary.json"))
LAM = cs["table1"]["gate_cluster|0.01"]["lambda_median"]
NAMES = {"none()": "none (declare benign)", "dedupe(key=txn_id)": "dedupe, keep first copy",
         "dedupe(keep=last, key=txn_id)": "dedupe, keep latest copy", "dedupe_business()": "dedupe business rows"}
FLOOR, INF = 1e-5, 3.0


def panel(ax, rec, title):
    cands = rec["candidates"]
    best = min(range(len(cands)), key=lambda i: (cands[i]["residual"], cands[i]["changed"], cands[i]["fix"] != "none()"))
    ys = list(range(len(cands)))[::-1]
    for y, c, i in zip(ys, cands, range(len(cands))):
        r = c["residual"]
        inf = r == float("inf")
        v = 40 if inf else max(r, FLOOR)
        col = "#0f7a55" if c["correct"] else RED
        ax.plot([FLOOR, v], [y, y], color=col, lw=1.6, alpha=0.85, solid_capstyle="butt")
        if inf:
            ax.annotate("", xy=(55, y), xytext=(30, y), arrowprops=dict(arrowstyle="-|>", color=col, lw=1.6))
        else:
            ax.scatter([v], [y], s=34 if i == best else 22, color=col, edgecolor=INK if i == best else "white",
                       lw=1.0 if i == best else 0.5, zorder=5)
        if c["fix"] == "dedupe(key=txn_id)" and c["changed"] == 0:
            name = "dedupe keys (changes nothing)"
        else:
            name = NAMES.get(c["fix"], c["fix"].replace("trim(to=", "trim to ").replace(")", " rows"))
        tags = ["right fix" if c["correct"] else "wrong fix"]
        if c["monitors_quiet"]:
            tags.append("monitors go quiet")
        if c["tier"] == "escalate":
            tags.append("escalate tier")
        if not c["invariants"]:
            tags.append("breaks an invariant")
        lab = "$\\infty$" if inf else ("0" if r < FLOOR else f"{r*100:.2g}%")
        ax.text(FLOOR, y + 0.2, name + ("  (gate's choice)" if i == best else ""), fontsize=6.5, va="bottom", ha="left",
                color=INK, weight="bold" if i == best else None)
        ax.text(0.035, y + 0.2, "; ".join(tags), fontsize=6.0, va="bottom", ha="left", color="#555555")
        ax.text(v * 1.45 if not inf else 20, y - 0.02 if not inf else y - 0.38, lab, fontsize=6.2, va="center",
                color="#333333", ha="left" if not inf else "center")
    ax.axvline(LAM, color=BLUE, lw=0.9, ls="--")
    ax.text(LAM * 1.12, -0.62, f"certified $\\hat\\lambda$ = {LAM*100:.2f}%", color=BLUE, fontsize=6.2, va="bottom")
    ax.set_xscale("log"); ax.set_xlim(FLOOR * 0.6, 60)
    ax.set_ylim(-0.7, len(cands) - 0.35); ax.set_yticks([])
    ax.spines["left"].set_visible(False)
    ax.set_xticks([1e-5, 1e-4, 1e-3, 1e-2, 1e-1, 1])
    ax.set_xticklabels(["0", "0.01", "0.1", "1", "10", "100"])
    ax.xaxis.set_minor_locator(mt.NullLocator())
    ax.set_xlabel("gap to the source's control totals, $\\rho$ (%)")
    ax.set_title(title, loc="left", fontsize=7.4)


fig, axs = plt.subplots(1, 2, figsize=(COL2, 2.1))
ctx = vd["context"]
panel(axs[0], vd, f"(a) Versioned duplicates: {ctx['rows']} rows loaded, {ctx['source_rows']} at source")
ctx2 = pr["context"]
panel(axs[1], pr, f"(b) Promotion day: {ctx2['rows']:,} rows, usual {ctx2['typical_rows_for_weekday']}, source {ctx2['source_rows']:,}")
fig.tight_layout(w_pad=2.2)
save(fig, "fig_example.pdf")
EXAMPLE = {"versioned": {"seed": vd["seed"], "partition": vd["partition"], "rows": ctx["rows"], "source_rows": ctx["source_rows"],
                         "cands": [(c["fix"], c["residual"], c["correct"], c["monitors_quiet"]) for c in vd["candidates"]]},
           "promo": {"seed": pr["seed"], "partition": pr["partition"], "rows": ctx2["rows"], "usual": ctx2["typical_rows_for_weekday"],
                     "source_rows": ctx2["source_rows"], "default": pr["default"],
                     "cands": [(c["fix"], c["residual"], c["correct"], c["monitors_quiet"], c["tier"]) for c in pr["candidates"]]},
           "lambda": LAM}


# ---------------------------------------------------------------------------
# 3. Automation against harm on the 1,000 held-out tables (Q1)
# ---------------------------------------------------------------------------
t1 = cs["table1"]
t2 = cs["table2"]
mt_ = json.load(open(R / "matched_summary.json"))
LEARNED_KEY = "own|learned_src"
learned = {a: t2[f"{LEARNED_KEY}|{a}"] for a in ("0.01", "0.02", "0.05")}

HFLOOR = 0.01
fig, ax = plt.subplots(figsize=(COL1, 2.55))
grid(ax, "both")


def yv(h):
    return max(h * 100, HFLOOR)


for name, key, col, mk, ls in (("residual gate, per table", "gate_cluster", BLUE, "o", "-"),
                               ("per incident (assumes independence)", "gate_incident", VIOLET, "s", ":")):
    pts = [t1[f"{key}|{a}"] for a in ("0.01", "0.02", "0.05")]
    ax.plot([p["automated"] * 100 for p in pts], [yv(p["table_harm"]) for p in pts], ls, marker=mk, ms=4, color=col,
            label=name, lw=1.2)
pts = [learned[a] for a in ("0.01", "0.02", "0.05")]
ax.plot([p["automated"] * 100 for p in pts], [yv(p["table_harm"]) for p in pts], "--", marker="D", ms=3.6, color=AQUA,
        label="learned evidence score, per table", lw=1.2)
for a, p in zip(("1%", "2%", "5%"), [t1[f"gate_cluster|{a}"] for a in ("0.01", "0.02", "0.05")]):
    ax.annotate(f"$\\alpha$={a}", (p["automated"] * 100, yv(p["table_harm"])), xytext=(-4, 5), textcoords="offset points",
                fontsize=6, color=BLUE, ha="right")
for key, lab, dx, dy in (("reconcile_0.01", "tolerance 1%", 4, -7), ("reconcile_0.02", "tolerance 2%", 4, -7),
                         ("reconcile_exact", "exact match (0)", 4, 2)):
    p = t1[key]
    ax.scatter([p["automated"] * 100], [yv(p["table_harm"])], marker="^", s=18, color=GREY, zorder=4)
    ax.annotate(lab, (p["automated"] * 100, yv(p["table_harm"])), xytext=(dx, dy), textcoords="offset points", fontsize=6, color=MUTED)
for key, lab, src, dx, dy in (("rules", "rules engine", t1, 6, 1), ("monitors", "monitor-checked", t1, -6, -9),
                              ("no_gate", "same pipeline,\nno threshold", mt_, 0, -17)):
    p = src[key]
    ax.scatter([p["automated"] * 100], [yv(p["table_harm"])], marker="X", s=26, color=RED, zorder=4)
    ax.annotate(lab, (p["automated"] * 100, yv(p["table_harm"])), xytext=(dx, dy), textcoords="offset points", fontsize=6,
                color="#a32d2e", ha="right" if dx < 0 else ("left" if dx > 0 else "center"))
ax.set_yscale("log"); ax.set_ylim(HFLOOR * 0.7, 60); ax.yaxis.set_major_formatter(pct)
ax.set_yticks([0.01, 0.1, 1, 10]); ax.set_yticklabels(["$\\leq$0.01", "0.1", "1", "10"])
ax.set_xlim(25, 100)
ax.set_xlabel("incidents handled without a person (%)")
ax.set_ylabel("silent harm per table (%)")
ax.legend(frameon=False, loc="upper center", bbox_to_anchor=(0.45, -0.2), ncol=2, fontsize=6, handlelength=2.2, columnspacing=1.0)
save(fig, "fig_tradeoff.pdf")


# ---------------------------------------------------------------------------
# 4. Labels needed: cohort size against certification, automation and held-out harm
# ---------------------------------------------------------------------------
co = json.load(open(R / "cohort_summary.json"))["cohorts"]
fig, axs = plt.subplots(1, 2, figsize=(COL2, 1.85))
cols = {"0.01": BLUE, "0.02": ORANGE, "0.05": AQUA}
for a, col in cols.items():
    xs, ys, unc = [], [], []
    for m in (100, 200, 400):
        v = co[f"cluster|{m}|{a}"]
        xs.append(m); ys.append(v["auto_mean"] * 100 if v["certified_share"] > 0 else 0)
        unc.append(v["certified_share"] == 0)
    axs[0].plot(xs, ys, "-", color=col, lw=1.2, label=f"$\\alpha$ = {float(a)*100:g}%")
    axs[0].text(415, ys[-1], f"$\\alpha$ = {float(a)*100:g}%", color=col, fontsize=6.5, va="center")
    for x, y, u in zip(xs, ys, unc):
        axs[0].scatter([x], [y], s=22, marker="o", facecolor="white" if u else col, edgecolor=col, lw=1.0, zorder=4)
axs[0].set_xticks([100, 200, 400]); axs[0].set_xlabel("labeled tables in the calibration cohort")
axs[0].set_ylabel("handled without a person (%)"); axs[0].set_ylim(-3, 85); grid(axs[0])
axs[0].set_xlim(80, 470)
axs[0].set_title("(a) What a cohort can certify", loc="left", fontsize=7.4)

x = 0
ticks, labels = [], []
for a, col in cols.items():
    for m in (100, 200, 400):
        v = co[f"cluster|{m}|{a}"]
        hs = [r["inst_harm"] * 100 for r in v["per_cohort"] if r["certified"]]
        if hs:
            jit = [x + (i - (len(hs) - 1) / 2) * min(0.05, 0.6 / len(hs)) for i in range(len(hs))]
            axs[1].scatter(jit, hs, s=8, color=col, edgecolor="white", lw=0.3, zorder=4)
        else:
            axs[1].scatter([x], [0.05], marker="x", s=16, color=MUTED, lw=0.9, zorder=4)
        ticks.append(x); labels.append(str(m)); x += 1
    axs[1].plot([x - 3.4, x - 0.6], [float(a) * 100] * 2, color=col, lw=1.0, ls="--")
    axs[1].text(x - 2, float(a) * 100 + 0.12, f"target {float(a)*100:g}%", fontsize=6, color=col, ha="center", va="bottom")
    x += 0.8
axs[1].set_xticks(ticks); axs[1].set_xticklabels(labels, fontsize=6.3)
axs[1].set_xlabel("labeled tables per cohort, grouped by target")
axs[1].set_ylabel("harm per table on 1,000\nheld-out tables (%)"); axs[1].set_ylim(0, 5.9); grid(axs[1])
axs[1].set_title("(b) Every certified cohort stayed under its target", loc="left", fontsize=7.4)
axs[1].text(0.0, 5.55, "$\\times$  nothing certified", fontsize=6, color=MUTED, va="top")
fig.tight_layout(w_pad=2.0)
save(fig, "fig_labels.pdf")


# ---------------------------------------------------------------------------
# 5. Drift: a year of operations with a new incident type at month 5 and staler totals from month 9
# ---------------------------------------------------------------------------
st = json.load(open(R / "stream_summary.json"))["0.02"]
months = list(range(4, 13))
fig, axs = plt.subplots(1, 2, figsize=(COL2, 1.8))
series = (("static", "calibrated once", RED, "-"), ("epoch", "monthly recalibration", ORANGE, "-"),
          ("epoch_memory", "recalibration + memory", BLUE, "-"), ("epoch_memory_frozen", "frozen memory (Lemma)", GREY, "--"))
for k, lab, col, ls in series:
    axs[0].plot(months, [st[k][str(m)]["harm"] * 100 for m in months], ls, marker="o", ms=2.6, color=col, label=lab, lw=1.2)
    axs[1].plot(months, [st[k][str(m)]["auto"] * 100 for m in months], ls, marker="o", ms=2.6, color=col, lw=1.2)
axs[0].axhline(2, color=INK, lw=0.6, ls=":")
axs[0].text(12.2, 2.05, "$\\alpha$ = 2%", fontsize=6, color=INK, va="bottom", ha="right")
for a in axs:
    for m, t in ((5, "new incident type"), (9, "staler totals")):
        a.axvline(m, color=MUTED, lw=0.5, ls="--")
    a.set_xlabel("month of operation"); a.set_xticks(months); grid(a)
axs[0].set_ylim(-0.15, 4.9)
axs[0].text(5.12, 4.85, "new incident type", fontsize=5.8, color=MUTED, va="top")
axs[0].text(9.12, 4.85, "staler totals", fontsize=5.8, color=MUTED, va="top")
axs[0].set_ylabel("silent harm (%)"); axs[1].set_ylabel("handled without a person (%)")
axs[0].set_title("(a) Harm", loc="left", fontsize=7.4); axs[1].set_title("(b) Automation", loc="left", fontsize=7.4)
fig.legend(*axs[0].get_legend_handles_labels(), frameon=False, loc="upper center", ncol=4, bbox_to_anchor=(0.5, 1.07), fontsize=6.6)
fig.tight_layout(w_pad=2.0)
save(fig, "fig_drift.pdf")


# ---------------------------------------------------------------------------
# 6. Real revisions of the JHU US state feed, month by month
# ---------------------------------------------------------------------------
inc = pd.read_csv(FEED, parse_dates=["date"])
g = json.load(open(R / "real_feed" / "gate_summary_0.01.json"))
lam2 = g["test"]["gate_incident|0.02"]["lambda"]
inc["month"] = inc["date"].dt.to_period("M").dt.to_timestamp()
inc["gate_applied"] = inc["score"] <= lam2
inc["gate_harm"] = inc["gate_applied"] & inc["fix_wrong"]
m = inc.groupby("month").agg(alerts=("state", "size"), keep=("none_wrong", "mean"), reload=("reload_wrong", "mean"),
                             gate=("gate_harm", "mean"), handled=("gate_applied", "mean")).reset_index()
test = inc[inc["date"] >= "2022-01-01"]
check = {"gate_test_harm": float(test["gate_harm"].mean()), "gate_test_handled": float(test["gate_applied"].mean()),
         "keep_test_harm": float(test["none_wrong"].mean()), "reload_test_harm": float(test["reload_wrong"].mean())}
fig, axs = plt.subplots(2, 1, figsize=(COL2, 2.9), sharex=True, gridspec_kw={"height_ratios": [1, 1.5]})
split = pd.Timestamp("2022-01-01")
axs[0].bar(m["month"], m["alerts"], width=24, color="#b9c9e6", lw=0)
axs[0].set_ylabel("alerts")
axs[0].yaxis.set_major_formatter(mt.FuncFormatter(lambda v, _: f"{v:,.0f}"))
for k, lab, col, ls in (("keep", "keep every load", RED, "-"), ("reload", "reload every alert", ORANGE, "-"),
                        ("gate", "gate, $\\alpha$ = 2%", BLUE, "-")):
    axs[1].plot(m["month"], m[k] * 100, ls, color=col, lw=1.2, label=lab)
axs[1].axhline(2, color=INK, lw=0.6, ls=":")
axs[1].set_ylabel("silent harm (% of alerts)")
for a in axs:
    a.axvline(split, color=MUTED, lw=0.8, ls="--"); grid(a)
axs[0].text(split - pd.Timedelta(days=20), axs[0].get_ylim()[1] * 0.95, "calibration: 2020 to 2021", ha="right", va="top", fontsize=6.4, color=MUTED)
axs[0].text(split + pd.Timedelta(days=20), axs[0].get_ylim()[1] * 0.95, "test: 2022 to 2023", ha="left", va="top", fontsize=6.4, color=MUTED)
axs[1].legend(frameon=False, loc="upper right", ncol=3, fontsize=6.6)
axs[1].set_ylim(0, max(8, float(m[["keep", "reload", "gate"]].max().max() * 100) * 1.1))
fig.tight_layout(h_pad=0.4)
save(fig, "fig_feed.pdf")

json.dump({"example": EXAMPLE, "learned_key": LEARNED_KEY, "feed_check": check, "feed_lambda_2pct": lam2,
           "feed_months": len(m)}, open(OUT / "figures_journal_check.json", "w"), indent=1, default=str)
print("written", sorted(p.name for p in OUT.glob("fig_*.pdf")))
print(json.dumps(check))
