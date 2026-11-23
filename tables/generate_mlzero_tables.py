"""Generate the AGE-ML vs MLZero comparison table and figure (RQ5).

Usage: python3 tables/generate_mlzero_tables.py <age-ml>/experiments/results <experiments-ageml-mlzero-benchmark>

AGE-ML: reference ("baseline") condition of the two hamlet_cv campaigns (results.csv);
tokens and cost are estimated from exact LLM call counts (see llm_usage.py).
MLZero: report/paired_cv_scores.csv of the two matched campaigns of the benchmark repository.
Overwrites tables/mlzero-comparison.tex and figures/campaign/mlzero-quality-tokens.pdf,
and prints the derived figures quoted in the text.
"""

import ast
import csv
import statistics as st
import sys
from pathlib import Path

from llm_usage import calls as llm_calls, cost as llm_cost, estimate

AGE, BENCH = Path(sys.argv[1]), Path(sys.argv[2])
OUT = Path(__file__).parent
FIGURES = OUT.parent / "figures" / "campaign"
BACKBONES = {  # label -> (AGE-ML campaign, MLZero campaign, model)
    "Gemini 2.5 Flash": ("gemini25-flash-hamlet-cv-w8-storage",
                         "mlzero-gemini-25-flash-hamlet-cv-s42-1h-local-factory-v5", "gemini-2.5-flash"),
    "Gemini 3.1 Flash Lite": ("gemini31-flash-lite-hamlet-cv-w8-storage",
                              "mlzero-gemini-31-flash-lite-hamlet-cv-s42-1h-local-factory-v5", "gemini-3.1-flash-lite"),
}
DATASETS = {
    "wilt": "Wilt", "texture": "Texture", "madelon": "Madelon", "har": "HAR",
    "adult": "Adult", "mnist_784": "MNIST\\_784", "california_housing": "California Housing",
    "ames_housing": "Ames Housing", "auto_mpg": "Auto MPG",
}
REGRESSION = {"california_housing", "ames_housing", "auto_mpg"}
SCORE = "Search CV Score (selection; not independent test)"


def secs(t):
    h, m, s = (int(x) for x in t.split(":"))
    return 3600 * h + 60 * m + s


def load():
    rows, ncalls = [], llm_calls()
    for bb, (age, mlz, model) in BACKBONES.items():
        for f in sorted((AGE / age / "baseline").glob("run-*/ageml-evaluation-v3/results.csv")):
            for r in csv.DictReader(open(f)):
                n = ncalls[(age, "baseline", f.parts[-3], r["Dataset"])]
                tokens, cost = estimate(age, n)
                rows.append(dict(bb=bb, sys="AGE-ML", ds=r["Dataset"], rep=int(f.parts[-3].split("-")[1]),
                                 score=float(r[SCORE]) if r[SCORE] else None, calls=n, tokens=tokens,
                                 cost=cost, wall=secs(r["Actual Time"])))
        for r in csv.DictReader(open(BENCH / "artifacts/campaigns" / mlz / "report/paired_cv_scores.csv")):
            u = ast.literal_eval(r["usage"])
            cost = llm_cost(model, u["input_tokens"], u.get("cache_read_tokens") or 0, u["output_tokens"])
            rows.append(dict(bb=bb, sys="MLZero", ds=r["dataset"], rep=int(r["repetition"]),
                             score=float(r["cv_score"]) if r["cv_score"] else None, calls=u["llm_calls"],
                             tokens=u["input_tokens"] + u["output_tokens"], cost=cost,
                             wall=float(r["search_wall_s"]), cpu=ast.literal_eval(r["resources"])["cpu_s"]))
    return rows


ROWS = load()


def sel(bb, system, ds=None):
    return [r for r in ROWS if r["bb"] == bb and r["sys"] == system and (ds is None or r["ds"] == ds)]


def scores(bb, system, ds):
    return [r["score"] for r in sel(bb, system, ds) if r["score"] is not None]


def fmt(v, big):
    return f"{v:.0f}" if big else f"{v:.3f}"


def cell(bb, system, ds):
    xs = scores(bb, system, ds)
    if not xs:
        return "--"
    big = ds in REGRESSION and st.mean(xs) >= 100  # format the deviation like its mean
    c = fmt(st.mean(xs), big) + (f" $\\pm$ {fmt(st.stdev(xs), big)}" if len(xs) > 1 else "")
    return c + (f" ({len(xs)})" if len(xs) < 5 else "")


def better(bb, ds):
    """+1 if AGE-ML is better, -1 if MLZero is, 0 if within the larger sd (rule of the protocol)."""
    a, m = scores(bb, "AGE-ML", ds), scores(bb, "MLZero", ds)
    if not m:
        return +1
    d = st.mean(a) - st.mean(m)
    if ds in REGRESSION:
        d = -d
    sd = max(st.stdev(a) if len(a) > 1 else 0, st.stdev(m) if len(m) > 1 else 0)
    return 0 if abs(d) <= sd else (1 if d > 0 else -1)


def mark(bb, ds, system):
    w = better(bb, ds)
    bold = (w == 1 and system == "AGE-ML") or (w == -1 and system == "MLZero")
    c = cell(bb, system, ds)
    return f"\\textbf{{{c}}}" if bold else c


def table():
    bbs = list(BACKBONES)
    body = []
    for ds, name in DATASETS.items():
        metric = "RMSE $\\downarrow$" if ds in REGRESSION else "BA $\\uparrow$"
        body.append(f"{name} & {metric} & " + " & ".join(mark(bb, ds, s) for bb in bbs for s in ("AGE-ML", "MLZero")) + " \\\\")
    body.append("\\hline")

    def summary(label, f):
        body.append(f"\\multicolumn{{2}}{{l}}{{{label}}} & " + " & ".join(f(sel(bb, s)) for bb in bbs for s in ("AGE-ML", "MLZero")) + " \\\\")

    summary("Runs with a eligible model", lambda g: f"{sum(r['score'] is not None for r in g)}/{len(g)}")
    summary("Wall time (min)", lambda g: f"{st.mean(r['wall'] for r in g) / 60:.1f}")
    summary("LLM calls", lambda g: f"{st.mean(r['calls'] for r in g):.0f}")
    summary("Tokens (M)", lambda g: f"{st.mean(r['tokens'] for r in g) / 1e6:.2f}")
    summary("Cost (\\$)", lambda g: f"{st.mean(r['cost'] for r in g):.2f}")
    lines = [
        "% !TEX root = ../paper-2026-agentic-automl-main.tex",
        "% Generated by tables/generate_mlzero_tables.py -- do not edit by hand.",
        "\\begin{table*}[t]", "    \\centering",
        "    \\caption{Predictive performance and resource consumption of \\ourapproach{} (reference configuration) and MLZero,"
        " with the same \\ac{LLM}, data, folds, and one-hour budget (RQ5).}",
        "    \\label{tab:mlzero-comparison}",
        "    \\begin{tabular}{llcccc}", "        \\hline",
        "        & & \\multicolumn{2}{c}{\\textit{Gemini 2.5 Flash}} & \\multicolumn{2}{c}{\\textit{Gemini 3.1 Flash Lite}} \\\\",
        "        Dataset & Metric & \\ourapproach{} & MLZero & \\ourapproach{} & MLZero \\\\", "        \\hline",
    ]
    lines += [f"        {b}" for b in body]
    lines += ["        \\hline", "    \\end{tabular}",
              "    \\par\\smallskip\\footnotesize Scores: mean $\\pm$ standard deviation of the ten-fold cross-validated score of the selected model"
              " over the runs with a eligible model, whose number is given in parentheses when lower than five."
              " In bold: the better system, when the difference exceeds the larger standard deviation."
              " Wall time, LLM calls, tokens (input and output, reasoning included), and cost are means over all 45 runs, failed ones included."
              " Costs use list prices, billing cached input tokens at 10\\%."
              " MLZero's tokens are recorded per run; \\ourapproach{}'s are estimated as its exact number of calls"
              " times the mean per-call usage of a sample of calls with recorded token usage.",
              "\\end{table*}", ""]
    (OUT / "mlzero-comparison.tex").write_text("\n".join(lines))


def report():
    for bb in BACKBONES:
        wins = {ds: better(bb, ds) for ds in DATASETS}
        print(bb, "AGE better:", [d for d, w in wins.items() if w == 1], "MLZero better:", [d for d, w in wins.items() if w == -1],
              "ties:", [d for d, w in wins.items() if w == 0])
        for ds in REGRESSION:  # relative RMSE reduction of MLZero on matched successful repetitions
            pairs = [(a["score"], m["score"]) for a in sel(bb, "AGE-ML", ds) for m in sel(bb, "MLZero", ds)
                     if a["rep"] == m["rep"] and m["score"] is not None]
            if pairs:
                print(f"  {ds}: MLZero RMSE reduction on {len(pairs)} matched reps = "
                      f"{100 * st.mean((a - m) / a for a, m in pairs):.1f}%")
        g = sel(bb, "MLZero")
        print(f"  MLZero CPU h/run {st.mean(r['cpu'] for r in g) / 3600:.1f}")
        for s in ("AGE-ML", "MLZero"):
            print(f"  {s}: calls {st.mean(r['calls'] for r in sel(bb, s)):.1f} tokens {st.mean(r['tokens'] for r in sel(bb, s)) / 1e6:.2f}M cost {st.mean(r['cost'] for r in sel(bb, s)):.3f}")


def figure():
    import matplotlib.pyplot as plt

    PURPLE, GREEN, INK, MUTED, GRID = "#414487", "#35b779", "#0b0b0b", "#52514e", "#e4e3df"  # viridis(0.2), viridis(0.7)
    plt.rcParams.update({
        "font.family": "serif", "font.serif": ["STIX Two Text", "STIXGeneral", "DejaVu Serif"], "mathtext.fontset": "stix",
        "font.size": 7, "axes.edgecolor": MUTED, "axes.labelcolor": INK, "xtick.color": MUTED, "ytick.color": MUTED,
        "axes.spines.top": False, "axes.spines.right": False, "pdf.fonttype": 42,
    })
    bbs = list(BACKBONES)
    fig, axes = plt.subplots(len(bbs), len(DATASETS), figsize=(7.2, 2.9), sharex=True, sharey="col")
    style = {"AGE-ML": (PURPLE, "o", "AGE-ML"), "MLZero": (GREEN, "s", "MLZero")}
    for j, (ds, name) in enumerate(DATASETS.items()):
        for i, bb in enumerate(bbs):
            ax = axes[i, j]
            ax.grid(True, color=GRID, linewidth=0.5)
            ax.set_xscale("log")
            for s, (colour, marker, _) in style.items():
                ok = [r for r in sel(bb, s, ds) if r["score"] is not None]
                ax.scatter([r["tokens"] / 1e6 for r in ok], [r["score"] for r in ok], s=14, color=colour, marker=marker,
                           edgecolor="white", linewidth=0.4, zorder=3)
            if ds in REGRESSION and i == 0:
                ax.yaxis.set_major_formatter(plt.FuncFormatter(lambda v, _: f"{v / 1000:.0f}k" if v >= 1000 else f"{v:.2f}"))
                ax.invert_yaxis()  # shared per column: up is better in every panel
            if i == 0:
                ax.set_title(name.replace("\\_", "_"), fontsize=7, color=INK)
        # failed MLZero runs: crosses on the lower edge, after the y-limits are settled
        for i, bb in enumerate(bbs):
            ax = axes[i, j]
            lo = ax.get_ylim()[0]
            failed = [r for r in sel(bb, "MLZero", ds) if r["score"] is None]
            ax.scatter([r["tokens"] / 1e6 for r in failed], [lo] * len(failed), s=16, marker="x", color=GREEN,
                       linewidth=0.8, clip_on=False, zorder=4)
    for i, bb in enumerate(bbs):
        axes[i, 0].set_ylabel(bb, fontsize=7)
    fig.supxlabel("Tokens per run (millions, logarithmic scale)", fontsize=7, y=0.04)
    for ax in axes.flat:
        ax.tick_params(labelsize=6)
        ax.set_xticks([0.1, 10]); ax.set_xticklabels(["0.1", "10"])
        ax.xaxis.set_minor_formatter(plt.NullFormatter())
    from matplotlib.lines import Line2D
    fig.legend(handles=[Line2D([], [], marker="o", linestyle="", color=PURPLE, label="AGE-ML"),
                        Line2D([], [], marker="s", linestyle="", color=GREEN, label="MLZero"),
                        Line2D([], [], marker="x", linestyle="", color=GREEN, label="MLZero, no eligible model")],
               loc="upper center", ncol=3, frameon=False, bbox_to_anchor=(0.5, 1.05), fontsize=7)
    fig.tight_layout(w_pad=0.3, h_pad=0.6)
    fig.savefig(FIGURES / "mlzero-quality-tokens.pdf", bbox_inches="tight")


table()
report()
figure()
