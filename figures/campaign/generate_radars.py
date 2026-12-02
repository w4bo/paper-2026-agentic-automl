#!/usr/bin/env python3
"""Generate the radar charts of the governance analysis (Section 6).

Usage (from the paper repository root):

    python figures/campaign/check_winning_specifications.py --age-ml ../age-ml
    python figures/campaign/generate_radars.py \
        --age-ml ../age-ml \
        --mlzero ../experiments-ageml-mlzero-benchmark

Inputs (read-only):
  * AGE-ML campaigns (results/gemini-run1 branch of the age-ml repository):
    experiments/results/<campaign>/<condition>/run-<r>/ageml-evaluation-v3/
      - results.csv               selected model, status, and cross-validated score of each run
      - protocol/**/validation_candidates.csv   one row per evaluated candidate (trial)
  * MLZero campaigns (results/mlzero-gemini branch of the benchmark repository):
    artifacts/campaigns/<campaign>/report/paired_cv_scores.csv  and
    artifacts/campaigns/<campaign>/runs/**/record.json, mlzero/node_*/...
  * tables/resources-gov1.tex: eligible-winner counts for the G3.1 ablation radar.
  * Dataset files (benchmark repository, artifacts/datasets-cv) for the RMSE of the mean predictor.
  * figures/campaign/winning-specification-checks.json: fresh checks of hash-verified
    selected G3.1 winners against each effective specification (reference specification for No CSP).

Outputs (in figures/campaign/):
  * governance-radar.pdf      AGE-ML vs MLZero (reference configuration)
  * ablation-radar.pdf        reference configuration vs the variants without a component
  * specification-radar.pdf   poor vs general vs specific specification
  * radar-metrics.json        run-level chart metrics

Metrics (all in [0, 100], higher is better; see Section 6 of the paper):
  nu                 normalised score of a run: BA for classification,
                     1 - RMSE / RMSE_0 for regression (RMSE_0: ten-fold RMSE of the training-fold mean);
                     clipped at 0; runs without a model count as 0
  reliability        share of runs producing a model (runs exceeding the overall budget are stopped and have none)
                     The ablation radar uses the share of runs with eligible winners from Table 5.
  repeatability      100 (1 - 2 mean_d sd_d), sd_d over the successful runs of dataset d (>= 2 runs)
  consistency        100 (1 - mean_d |mean nu_d(G2.5) - mean nu_d(G3.1)|)
  alternatives       100 min(1, n / 30); n: mean successfully evaluated pipelines/solutions per run;
                     30 is a shared normalisation reference, not MLZero's executed iteration cap
  performance        mean over datasets of the mean nu of their successful runs
  judge-adjusted performance: only the winning pipeline per run contributes: nu=0 for a
                     semantic violation, otherwise real normalised performance; average winners.
  specification-adjusted performance: only No CSP and No semantic retry use this plotted
                     penalty, zeroing confirmed specification violations of the selected winner.
                     Reference, No runtime retry and specification variants retain raw performance.
                     Figure 6 and predictive-score tables retain unadjusted performance.
                     Only G3.1 is plotted for the ablation and specification charts.
"""

import argparse
import ast
import csv
import glob
import gzip
import hashlib
import json
import math
import os
import re
import statistics as st

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402

csv.field_size_limit(10**9)

CLASSES = {"wilt": 2, "texture": 11, "madelon": 2, "har": 6, "adult": 2, "mnist_784": 10}
TARGETS = {"ames_housing": "SalePrice", "california_housing": "median_house_value", "auto_mpg": "class"}
DATASETS = list(CLASSES) + list(TARGETS)
REPS = 5
LLMS = {"g25": "G2.5", "g31": "G3.1"}
AGE_CAMPAIGNS = {"g25": "gemini25-flash-hamlet-cv-w8-storage", "g31": "gemini31-flash-lite-hamlet-cv-w8-storage"}
MLZ_CAMPAIGNS = {
    "g25": "mlzero-gemini-25-flash-hamlet-cv-s42-1h-local-factory-v5",
    "g31": "mlzero-gemini-31-flash-lite-hamlet-cv-s42-1h-local-factory-v5",
}
CONDITIONS = {
    "reference": "baseline",
    "no_csp": "no-csp",
    "no_semantic_retry": "validation-no-semantic-retry",
    "no_runtime_retry": "validation-no-execution-retry",
    "poor": "specification-poor",
    "specific": "specification-specific",
}
ABLATION_VARIANTS = [
    ("Reference", "reference", "Reference"),
    ("No CSP", "no_csp", "No CSP"),
    ("No semantic retry", "no_semantic_retry", r"No sem.\ retry"),
    ("No runtime retry", "no_runtime_retry", r"No run.\ retry"),
]
SPECIFICATION_VARIANTS = [("General (reference)", "reference"), ("Poor", "poor"), ("Specific", "specific")]
REFERENCE_ITERATION_BUDGET = 30
SCORE_COLUMN = "Search CV Score (selection; not independent test)"


# --------------------------------------------------------------------------- inputs
def rmse_of_mean_predictor(mlzero_root):
    """Ten-fold (unshuffled) RMSE of the training-fold mean, per regression dataset."""
    out = {}
    for dataset, target in TARGETS.items():
        path = glob.glob(os.path.join(mlzero_root, "artifacts", "datasets-cv", dataset, "*", "data.csv.gz"))[0]
        with gzip.open(path, "rt") as handle:
            y = [float(row[target]) for row in csv.DictReader(handle)]
        n, k = len(y), 10
        sizes = [n // k + (1 if i < n % k else 0) for i in range(k)]
        start, rmses = 0, []
        for size in sizes:
            test, train = y[start:start + size], y[:start] + y[start + size:]
            mean = sum(train) / len(train)
            rmses.append(math.sqrt(sum((v - mean) ** 2 for v in test) / size))
            start += size
        out[dataset] = sum(rmses) / k
    return out


def normalise(dataset, score, rmse0):
    if score is None:
        return 0.0
    if dataset in CLASSES:
        return score  # balanced accuracy
    return max(0.0, 1 - score / rmse0[dataset])


def age_runs(age_root, llm, condition):
    """Selected scores and mean number of successfully evaluated pipeline alternatives per run."""
    base = os.path.join(age_root, "experiments", "results", AGE_CAMPAIGNS[llm], CONDITIONS[condition])
    scores = {d: [None] * REPS for d in DATASETS}
    explored = 0
    for r in range(1, REPS + 1):
        run_dir = os.path.join(base, "run-%d" % r, "ageml-evaluation-v3")
        results = os.path.join(run_dir, "results.csv")
        if os.path.exists(results):
            for row in csv.DictReader(open(results)):
                if row["Dataset"] in scores and row["Status"] == "completed" and row[SCORE_COLUMN]:
                    scores[row["Dataset"]][r - 1] = float(row[SCORE_COLUMN])
        pipelines = set()
        for path in glob.glob(os.path.join(run_dir, "protocol", "*", "*", "validation_candidates.csv")):
            dataset = os.path.basename(os.path.dirname(os.path.dirname(path)))
            for row in csv.DictReader(open(path)):
                if row.get("fit_succeeded") == "True" and (row.get("cv_fold_scores") or row.get("validation_score")):
                    pipelines.add((dataset, row["pipeline_id"]))
        explored += len(pipelines)
    return scores, explored / (len(DATASETS) * REPS)


# --------------------------------------------------------------------------- MLZero budget audit
def _fit_time_limits(code):
    """Time limits of the AutoGluon predictor fit calls in a generated program (None: unbounded).

    Returns None if the program cannot be parsed. Limits given as names are resolved from
    module-level assignments and default arguments; limits that cannot be resolved are taken
    as bounded (so the audit gives a lower bound on violations)."""
    try:
        tree = ast.parse(code)
    except SyntaxError:
        return None
    env = {}
    for node in ast.walk(tree):
        if isinstance(node, ast.Assign):
            for target in node.targets:
                try:
                    env[ast.unparse(target).replace("self.", "")] = eval(ast.unparse(node.value), {}, dict(env))
                except Exception:
                    pass
        elif isinstance(node, ast.FunctionDef) and node.args.defaults:
            names = [a.arg for a in node.args.args][-len(node.args.defaults):]
            for name, default in zip(names, node.args.defaults):
                try:
                    env[name] = eval(ast.unparse(default), {}, dict(env))
                except Exception:
                    pass
    limits = []
    for node in ast.walk(tree):
        if isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute) and node.func.attr == "fit" \
                and "redictor" in ast.unparse(node.func.value):
            kwargs = {k.arg: k.value for k in node.keywords if k.arg}
            if "time_limit" not in kwargs or ast.unparse(kwargs["time_limit"]) == "None":
                limits.append(None)
                continue
            try:
                limits.append(float(eval(ast.unparse(kwargs["time_limit"]).replace("self.", ""), {}, dict(env))))
            except Exception:
                limits.append(float("nan"))  # unresolved: taken as bounded
    return limits


def mlzero_budget_violations(camp):
    """{(dataset, repetition): node id} of runs whose selected program does not bound its fits within the
    remaining budget (reported in Section 6.4; such runs are not invalidated if they finish in time)."""
    violations = {}
    for row in csv.DictReader(open(os.path.join(camp, "report", "mlzero_runs.csv"))):
        match = re.search(r"'node_id': (\d+)", row.get("selected") or "")
        if not match:
            continue
        attempt = os.path.join(camp, row["attempt"].split("/campaigns/", 1)[1].split("/", 1)[1])
        states = os.path.join(attempt, "mlzero", "node_%s" % match.group(1), "states")
        code_path = os.path.join(states, "python_code.py")
        if not os.path.exists(code_path):
            continue
        limits = _fit_time_limits(open(code_path, errors="ignore").read()) or []
        remaining = re.findall(r"Remaining TOTAL search time[^:]*: (\d+) seconds",
                               open(os.path.join(states, "python_coder_prompt.txt"), errors="ignore").read())
        remaining = int(remaining[-1]) if remaining else None
        if any(l is None for l in limits) or \
                (remaining and any(l == l and 10 * l > remaining for l in limits if l is not None)):
            violations[(row["dataset"], int(row["repetition"]))] = int(match.group(1))
    return violations


def mlzero_runs(mlzero_root, llm):
    """Selected scores and mean number of successfully evaluated solutions per run."""
    camp = os.path.join(mlzero_root, "artifacts", "campaigns", MLZ_CAMPAIGNS[llm])
    scores = {d: [None] * REPS for d in DATASETS}
    for row in csv.DictReader(open(os.path.join(camp, "report", "paired_cv_scores.csv"))):
        if row["status"] == "completed" and row["cv_score"]:
            scores[row["dataset"]][int(row["repetition"]) - 1] = float(row["cv_score"])
    explored = 0
    for record_path in glob.glob(os.path.join(camp, "runs", "*", "rep-*", "*", "attempt-*", "record.json")):
        record = json.load(open(record_path))
        if not record.get("final"):
            continue
        for node in glob.glob(os.path.join(os.path.dirname(record_path), "mlzero", "node_[0-9]*")):
            evaluation = os.path.join(node, "output", "cv_evaluation.json")
            if os.path.exists(evaluation):
                try:
                    explored += bool(json.load(open(evaluation)).get("fold_scores"))
                except ValueError:
                    pass
    return scores, explored / (len(DATASETS) * REPS)


# --------------------------------------------------------------------------- metrics
def summary(scores, rmse0):
    nus = {d: [normalise(d, s, rmse0) if s is not None else None for s in v] for d, v in scores.items()}
    runs = len(DATASETS) * REPS
    ok = sum(s is not None for v in scores.values() for s in v)
    spreads = [st.pstdev([x for x in v if x is not None]) for v in nus.values() if sum(x is not None for x in v) >= 2]
    means = {d: st.mean([x if x is not None else 0.0 for x in v]) for d, v in nus.items()}
    return {
        "reliability": 100 * ok / runs,
        "repeatability": 100 * (1 - 2 * st.mean(spreads)),
        "performance": 100 * st.mean(st.mean(x for x in v if x is not None)
                                     for v in nus.values() if any(x is not None for x in v)),
        "_means": means,
    }


def consistency(m25, m31):
    return 100 * (1 - st.mean(abs(m25[d] - m31[d]) for d in DATASETS))


def alternatives(n):
    return 100 * min(1.0, n / REFERENCE_ITERATION_BUDGET)


def judge_adjusted_performance(age_root, llm, condition, scores, rmse0):
    """Use only each run's winning pipeline: semantic violation -> 0, otherwise real nu.

    With semantic retry enabled the execution gate rejects noncompliant code;
    repaired past rejections do not invalidate the winner. Without semantic retry,
    read the winning pipeline's complete runtime semantic-feedback summary.
    Average successful winners within datasets, then datasets, as in summary().
    Never replace a winner or use static-audit findings.
    """
    by_dataset = []
    rejected = checked = 0
    for dataset, runs in scores.items():
        values = []
        for rep, score in enumerate(runs, 1):
            if score is None:
                continue
            violation = False
            if condition == "no_semantic_retry":
                root = os.path.join(age_root, "experiments", "results", AGE_CAMPAIGNS[llm],
                                    CONDITIONS[condition], "run-%d" % rep, "ageml-evaluation-v3")
                results = {r["Dataset"]: r for r in csv.DictReader(open(os.path.join(root, "results.csv")))}
                identity = results[dataset]["Run Identity"]
                matched = False
                for path in glob.glob(os.path.join(root, "protocol", dataset, "*", "selection.json")):
                    selection = json.load(open(path))
                    if selection.get("run_identity") != identity:
                        continue
                    winner = str(selection["selected"]["pipeline_id"])
                    feedback_path = os.path.join(os.path.dirname(path), "exploration_failures.json")
                    records = [r for r in json.load(open(feedback_path)) if str(r["pipeline_id"]) == winner]
                    if len(records) != 1:
                        raise ValueError("Missing/ambiguous winning-pipeline semantic summary: " + path)
                    violation = bool(records[0].get("semantic_feedback"))
                    matched = True
                    break
                if not matched:
                    raise ValueError("Missing selected-pipeline runtime record: " + root + "/" + dataset)
            checked += 1
            rejected += violation
            values.append(0.0 if violation else normalise(dataset, score, rmse0))
        if values:
            by_dataset.append(st.mean(values))
    return {
        "judge_adjusted_performance": 100 * st.mean(by_dataset) if by_dataset else 0.0,
        "winning_pipeline_semantic_rejections": rejected,
        "winning_pipelines_checked": checked,
    }


def specification_adjusted_performance(checks, condition, scores, rmse0, age_root):
    """Zero only a confirmed specification violation of the already selected winner."""
    records = {(r["dataset"], r["repetition"]): r for r in checks["winners"] if r["condition"] == condition}
    by_dataset = []
    outcomes = {"confirmed_violation": 0, "no_detected_violation": 0}
    used = 0
    for dataset, runs in scores.items():
        values = []
        for rep, score in enumerate(runs, 1):
            if score is None:
                continue
            record = records[dataset, rep]
            if record["outcome"] not in outcomes:
                raise ValueError("Undetermined winning-pipeline specification check: " + str((condition, dataset, rep)))
            if not math.isclose(record["original_score"], score, rel_tol=1e-12, abs_tol=1e-12):
                raise ValueError("Stale winning-pipeline score in specification checks")
            source = open(os.path.join(age_root, record["source"]), "rb").read().replace(b"\r\n", b"\n")
            if hashlib.sha256(source).hexdigest() != record["code_sha256"]:
                raise ValueError("Winning code changed; rerun check_winning_specifications.py")
            outcomes[record["outcome"]] += 1
            used += 1
            values.append(0.0 if record["outcome"] == "confirmed_violation" else normalise(dataset, score, rmse0))
        if values:
            by_dataset.append(st.mean(values))
    assert used == len(records)
    return {
        "specification_adjusted_performance": 100 * st.mean(by_dataset) if by_dataset else 0.0,
        "winning_specification_violations": outcomes["confirmed_violation"],
        "winning_no_detected_specification_violation": outcomes["no_detected_violation"],
    }


# --------------------------------------------------------------------------- plotting
plt.rcParams.update({"font.family": "serif", "font.size": 10})
PALETTE = ["#257de0", "#f47230", "#00b894", "#6a4ce2"]


def radar(ax, axes, series, title=None):
    angles = np.linspace(0, 2 * np.pi, len(axes), endpoint=False).tolist()
    angles += angles[:1]
    for idx, (label, values, colour, style, marker) in enumerate(series):
        v = list(values) + [values[0]]
        ax.plot(angles, v, ls=style, color=colour, lw=1.8, marker=marker, ms=4, mec="white", mew=0.6, label=label,
                zorder=10 - idx)
        if style == "-":
            ax.fill(angles, v, color=colour, alpha=0.06, zorder=1)
    ax.set_theta_offset(np.pi / 2)
    ax.set_theta_direction(-1)
    ax.set_xticks(angles[:-1])
    ax.set_xticklabels(axes, fontsize=10)
    for label, angle in zip(ax.get_xticklabels(), angles[:-1]):
        label.set_horizontalalignment("left" if 0 < angle < np.pi else "right" if angle > np.pi else "center")
    ax.set_ylim(0, 100)
    ax.set_yticks([25, 50, 75, 100])
    ax.set_yticklabels(["25", "50", "75", "100"], fontsize=8, color="#888888")
    ax.set_rlabel_position(20)
    ax.grid(color="#dddddd", lw=0.6)
    ax.spines["polar"].set_color("#cccccc")
    ax.tick_params(axis="x", pad=13)
    if title:
        ax.set_title(title, fontsize=12, pad=24)


def ablation_eligibility(table_path):
    """Read the eligible-winner percentages from the active G3.1 table rows."""
    counts = {}
    with open(table_path, encoding="utf-8") as table:
        for line in table:
            label, _, cells = line.strip().partition("&")
            label = label.strip()
            if label in {variant[2] for variant in ABLATION_VARIANTS}:
                count, total = map(int, re.search(r"(\d+)\s*/\s*(\d+)", cells.split("&")[0]).groups())
                counts[label] = 100 * count / total
    return {condition: counts[label] for _, condition, label in ABLATION_VARIANTS}


def plot_configuration_radar(filename, configs, metrics, eligible_reliability=None):
    axes = ["Reliability", "Repeatability", "Cross-LLM\nconsistency",
            "Explored\nalternatives", "Predictive\nperformance"]
    keys = ["reliability", "repeatability", "consistency", "alternatives", "plotted_performance"]
    looks = [("-", "o"), ("--", "s"), (":", "^"), ("-.", "D")]
    fig = plt.figure(figsize=(5.2, 5.2))
    ax = fig.add_axes([0.25, 0.28, 0.50, 0.50], projection="polar")
    series = []
    for i, (label, condition) in enumerate(configs):
        row = metrics[f"ageml/{condition}/g31"]
        values = [row[k] if row[k] is not None else float("nan") for k in keys]
        if eligible_reliability is not None:
            values[0] = eligible_reliability[condition]
        if row["plotted_performance_specification_adjusted"]:
            label += "*"
        series.append((label, values, PALETTE[i], *looks[i]))
    radar(ax, axes, series)
    handles, labels = ax.get_legend_handles_labels()
    fig.legend(handles, labels, loc="lower center", ncol=2, frameon=False, fontsize=9,
               bbox_to_anchor=(0.5, 0.04))
    fig.savefig(filename, bbox_inches="tight", pad_inches=0.02)
    plt.close(fig)


def plot_ablation_radar(paper, metrics):
    eligible = ablation_eligibility(os.path.join(paper, "tables", "resources-gov1.tex"))
    configs = [(label, condition) for label, condition, _ in ABLATION_VARIANTS]
    filename = os.path.join(paper, "figures", "campaign", "ablation-radar.pdf")
    plot_configuration_radar(filename, configs, metrics, eligible)


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--age-ml", default="../age-ml")
    parser.add_argument("--mlzero", default="../experiments-ageml-mlzero-benchmark")
    parser.add_argument("--paper", default=".")
    args = parser.parse_args()
    outdir = os.path.join(args.paper, "figures", "campaign")

    rmse0 = rmse_of_mean_predictor(args.mlzero)
    metrics = {}
    with open(os.path.join(outdir, "winning-specification-checks.json")) as handle:
        specification_checks = json.load(handle)

    # AGE-ML conditions
    for condition in CONDITIONS:
        per_llm = {}
        for llm in LLMS:
            scores, n = age_runs(args.age_ml, llm, condition)
            row = summary(scores, rmse0)
            row.update(judge_adjusted_performance(args.age_ml, llm, condition, scores, rmse0))
            if llm == "g31":
                row.update(specification_adjusted_performance(specification_checks, condition, scores, rmse0, args.age_ml))
                checked_for_plot = condition in {"no_csp", "no_semantic_retry"}
                row["plotted_performance"] = row["specification_adjusted_performance"] if checked_for_plot else row["performance"]
                row["plotted_performance_specification_adjusted"] = checked_for_plot
            row.update(alternatives=alternatives(n), explored_per_run=n, reference_budget=REFERENCE_ITERATION_BUDGET)
            per_llm[llm] = row
        cons = consistency(per_llm["g25"]["_means"], per_llm["g31"]["_means"])
        for llm in LLMS:
            per_llm[llm]["consistency"] = cons
            metrics["ageml/%s/%s" % (condition, llm)] = {k: v for k, v in per_llm[llm].items() if not k.startswith("_")}

    # MLZero
    per_llm = {}
    for llm in LLMS:
        scores, n = mlzero_runs(args.mlzero, llm)
        row = summary(scores, rmse0)
        row.update(alternatives=alternatives(n), explored_per_run=n, reference_budget=REFERENCE_ITERATION_BUDGET)
        per_llm[llm] = row
    cons = consistency(per_llm["g25"]["_means"], per_llm["g31"]["_means"])
    for llm in LLMS:
        per_llm[llm]["consistency"] = cons
        metrics["mlzero/%s" % llm] = {k: v for k, v in per_llm[llm].items() if not k.startswith("_")}

    with open(os.path.join(outdir, "radar-metrics.json"), "w") as handle:
        json.dump(metrics, handle, indent=1, sort_keys=True)

    styles = {"g25": ("-", "o"), "g31": ("--", "^")}

    # 1. AGE-ML vs MLZero
    gov_axes = ["Reliability", "Repeatability", "Cross-LLM\nconsistency",
                "Explored\nalternatives", "Predictive\nperformance"]
    gov_keys = ["reliability", "repeatability", "consistency", "alternatives", "performance"]
    fig = plt.figure(figsize=(5.2, 5.2))
    ax = fig.add_axes([0.25, 0.28, 0.50, 0.50], projection="polar")
    series = []
    for system, key, colour in (("AGE-ML", "ageml/reference/%s", PALETTE[0]), ("MLZero", "mlzero/%s", PALETTE[1])):
        for llm, (style, marker) in styles.items():
            m = metrics[key % llm]
            series.append(("%s, %s" % (system, LLMS[llm]), [m[k] for k in gov_keys], colour, style, marker))
    radar(ax, gov_axes, series)
    handles, labels = ax.get_legend_handles_labels()
    fig.legend(handles, labels, loc="lower center", bbox_to_anchor=(0.5, 0.04),
               ncol=2, frameon=False, fontsize=9)
    fig.savefig(os.path.join(outdir, "governance-radar.pdf"), bbox_inches="tight", pad_inches=0.02)
    plt.close(fig)

    # 2-3. G3.1 only.
    plot_ablation_radar(args.paper, metrics)
    plot_configuration_radar(os.path.join(outdir, "specification-radar.pdf"), SPECIFICATION_VARIANTS, metrics)

    for key in sorted(metrics):
        print(key, {k: round(v, 2) if v is not None else None for k, v in metrics[key].items()})


if __name__ == "__main__":
    main()
