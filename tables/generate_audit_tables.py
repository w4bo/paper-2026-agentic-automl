"""Generate the static-audit tables and figure (plan fidelity, specification compliance, search coverage).

Usage, from the paper root:
    uv run --no-project --with pyyaml --with pydantic --with pandas --with matplotlib \
        python tables/generate_audit_tables.py <age-ml checkout>

Inputs (all in the age-ml checkout, results branch):
- gpt-analysis/<backbone>-compliance-r1-r5/tables/{instance,implementation,run}_audit.csv and
  individual_findings.csv, produced by scripts/compliance_audit.py (static analysis of the generated code
  against the hash-verified planned recipe; the code is never executed);
- experiments/results/<campaign>/<condition>/run-*/.../exploration_failures.json (judge verdicts per pipeline);
- the effective specifications (base, poor, specific) used by each condition.
Specification compliance is checked with AGE-ML's own SpecificationValidator (ageml.specification.validation).
Overwrites tables/audit-*.tex and figures/campaign/plan-fidelity.pdf.
"""

import csv
import json
import statistics as st
import sys
from collections import Counter, defaultdict
from pathlib import Path

AGEML = Path(sys.argv[1]).resolve()
sys.path[:0] = [str(AGEML), str(AGEML / "scripts")]
from _compliance_checks import CLASSES  # noqa: E402
from ageml.common.types import Step  # noqa: E402
from ageml.specification import Specification  # noqa: E402
from ageml.specification.validation import SpecificationValidator  # noqa: E402

csv.field_size_limit(10**9)
OUT = Path(__file__).parent
BACKBONES = {  # audit directory -> (campaign directory, label)
    "gemini25": ("gemini25-flash-hamlet-cv-w8-storage", "Gemini 2.5 Flash"),
    "gemini31": ("gemini31-flash-lite-hamlet-cv-w8-storage", "Gemini 3.1 Flash Lite"),
}
CONDITIONS = {
    "baseline": "Reference",
    "specification-poor": "Poor specification",
    "specification-specific": "Specific specification",
    "no-csp": "No CSP",
    "validation-no-semantic-retry": "No semantic retry",
    "validation-no-execution-retry": "No runtime retry",
}
DATASETS = {
    "wilt": "Wilt", "texture": "Texture", "madelon": "Madelon", "har": "HAR",
    "adult": "Adult", "mnist_784": "MNIST\\_784", "california_housing": "California Housing",
    "ames_housing": "Ames Housing", "auto_mpg": "Auto MPG",
}
RUNS = 45
KINDS = {"unlisted_component": "unplanned", "missing_declared_component": "missing",
         "declared_order_violation": "order", "hyperparameter_mismatch": "hyperparameter",
         "wrong_task_recipe": "task"}


def table(path):
    return list(csv.DictReader(open(path)))


def spec_for(camp_dir, cond, ds):
    if cond == "specification-poor":
        path = AGEML / "experiments/results" / camp_dir / "specifications/poor.yml"
    elif cond == "specification-specific":
        path = AGEML / "experiments/results" / camp_dir / f"specifications/specific/{ds}.yml"
    else:
        path = AGEML / json.load(open(AGEML / "experiments/results" / camp_dir / "campaign.json"))["config"]["specification"]
    return Specification.parse(path.read_text())


SPECS = {}


REGRESSION = {"california_housing", "ames_housing", "auto_mpg"}


def violates(camp_dir, cond, ds, steps, order_violation=False):
    """Step rules via SpecificationValidator, which skips dataset conditions; the only dataset-conditioned
    constraints of these specifications select the learning task, so that is checked directly."""
    task = "regression" if ds in REGRESSION else "classification"
    if any(n in ("classification", "regression") and n != task for n, _ in steps):
        return True
    key =(camp_dir, cond if cond.startswith("specification") else "base", ds if cond == "specification-specific" else "")
    if key not in SPECS:
        SPECS[key] = spec_for(camp_dir, cond, ds)
    ok, _ = SpecificationValidator(SPECS[key]).validate_pipeline(
        [Step(name=n, candidate=c, hyperparameters={}) for n, c in steps])
    return order_violation or not ok


def implemented(recipe, findings):
    """Planned steps, minus components missing from the code, plus unplanned ones (unknown classes kept as such)."""
    steps = {(s["name"], s["candidate"]) for s in recipe}
    inverse = {cls: c for c, cls in CLASSES.items()}
    for f in findings:
        if f["type"] == "missing_declared_component":
            steps = {s for s in steps if CLASSES.get(s[1]) != f["component"]}
        elif f["type"] == "unlisted_component":
            c = inverse.get(f["component"])
            steps.add((STEP_OF_CANDIDATE.get(c, "<" + f["component"] + ">"), c or f["component"]))
    rank = list(dict.fromkeys(STEP_OF_CANDIDATE.values()))  # specification order of the steps
    return sorted(steps, key=lambda s: rank.index(s[0]) if s[0] in rank else -1), any(f["type"] == "declared_order_violation" for f in findings)


STEP_OF_CANDIDATE = {}


def analyse(key, camp_dir):
    d = AGEML / "gpt-analysis" / f"{key}-compliance-r1-r5" / "tables"
    findings = defaultdict(list)
    for f in table(d / "individual_findings.csv"):
        findings[(f["run_identity"], f["pipeline_id"], f["code_sha256"])].append(f)
    for k, fs in findings.items():  # the same finding is repeated for every fitted instance of a version
        findings[k] = list({json.dumps(f, sort_keys=True): f for f in fs}.values())
    instances = table(d / "instance_audit.csv")
    # Forgive max_iter mismatches where the plan has both components sharing that name (iterative imputer and
    # neural network): AGE-ML passes hyperparameters by flat name, so one value reaches both (a known bug).
    clash = {(r["run_identity"], r["pipeline_id"], r["code_sha256"]) for r in instances
             if {"iterative_imputer"} <= (c := {s["candidate"] for s in json.loads(r["requested_steps"])})
             and c & {"nn", "nn_regressor"}}
    for k in clash:
        findings[k] = [f for f in findings[k] if not (f["type"] == "hyperparameter_mismatch" and f["parameter"] == "max_iter")]
    resolved = {(r["condition"], r["dataset"], r["repetition"]) for r in table(d / "run_audit.csv")
                if r["audit_outcome"] in ("confirmed_violation", "no_detected_violation")}
    base = spec_for(camp_dir, "baseline", "")
    STEP_OF_CANDIDATE.update({c.name: s.id for s in base.steps for c in s.candidates})

    res = {}
    for cond in CONDITIONS:
        I = [r for r in instances if r["condition"] == cond]
        plans, fitted, configs, winners = defaultdict(set), defaultdict(set), defaultdict(set), {}
        for r in I:
            k = (r["dataset"], r["repetition"])
            struct = tuple((s["name"], s["candidate"]) for s in json.loads(r["requested_steps"]))
            plans[k].add(struct)
            if r["fit_succeeded"] == "True":
                fitted[k].add(struct)
                configs[k].add((struct, r["selected_parameters"]))
            if r["winner"] == "True":
                winners[k] = r
        versions = [r for r in table(d / "implementation_audit.csv") if r["condition"] == cond and r["resolved"] == "True"]
        kinds = Counter()
        for v in versions:
            for kind in {KINDS[f["type"]] for f in findings[(v["run_identity"], v["pipeline_id"], v["code_sha256"])]}:
                kinds[kind] += 1
        deviating = sum(bool(findings[(v["run_identity"], v["pipeline_id"], v["code_sha256"])]) for v in versions)
        outcomes = Counter(r["audit_outcome"] for r in table(d / "run_audit.csv") if r["condition"] == cond)
        dev = {k: bool(findings[(w["run_identity"], w["pipeline_id"], w["code_sha256"])])
               for k, w in winners.items() if (cond, *k) in resolved}
        spec_bad_winners = 0
        for (ds, rep), w in winners.items():
            fs = findings[(w["run_identity"], w["pipeline_id"], w["code_sha256"])]
            steps, order_bad = implemented(json.loads(w["requested_steps"]), fs)
            spec_bad_winners += violates(camp_dir, cond, ds, steps, order_bad)
        res[cond] = dict(
            plan_bad_runs=sum(any(violates(camp_dir, cond, ds, p) for p in ps) for (ds, rep), ps in plans.items()),
            winners=len(winners), spec_bad_winners=spec_bad_winners,
            deviating_winners=sum(dev.values()), clean_winners=len(dev) - sum(dev.values()),
            undetermined=sum(v for o, v in outcomes.items() if o not in
                             ("confirmed_violation", "no_detected_violation", "not_applicable")),
            versions=len(versions), deviating=deviating, kinds=kinds,
            structures=sum(len(v) for v in fitted.values()) / RUNS, configs=sum(len(v) for v in configs.values()) / RUNS,
            admissible=None,
        )
        if cond == "baseline":  # per-dataset breakdown for the effectiveness analysis
            per = {}
            for ds in DATASETS:
                vs = [v for v in versions if v["dataset"] == ds]
                dk = Counter()
                for v in vs:
                    for kind in {KINDS[f["type"]] for f in findings[(v["run_identity"], v["pipeline_id"], v["code_sha256"])]}:
                        dk[kind] += 1
                per[ds] = dict(clean=sum(not v for (d_, _), v in dev.items() if d_ == ds),
                               runs=sum(r[0] == ds for r in plans),
                               versions=len(vs),
                               deviating=sum(bool(findings[(v["run_identity"], v["pipeline_id"], v["code_sha256"])]) for v in vs),
                               kinds=dk)
            res["per_dataset"] = per
    res["judge"] = judge_vs_audit(camp_dir, findings, d)
    res["coverage"] = Counter(r["audit_status"] for r in instances)
    return res


def judge_vs_audit(camp_dir, findings, d):
    """No semantic retry: rejected code is executed and registered, so the audit sees it."""
    versions = defaultdict(list)
    for v in table(d / "implementation_audit.csv"):
        if v["condition"] == "validation-no-semantic-retry" and v["resolved"] == "True":
            fs = findings[(v["run_identity"], v["pipeline_id"], v["code_sha256"])]
            versions[(v["dataset"], v["repetition"], v["pipeline_id"])].append(
                (bool(fs), any(f["type"] == "unlisted_component" for f in fs)))
    groups = defaultdict(list)
    root = AGEML / "experiments/results" / camp_dir / "validation-no-semantic-retry"
    for f in root.glob("run-*/ageml-evaluation-v3/protocol/*/*/exploration_failures.json"):
        rep, ds = f.parts[-6][4:], f.parts[-3]
        for p in json.load(open(f)):
            vs = versions.get((ds, rep, str(p["pipeline_id"])))
            if vs:
                n = len(p["semantic_feedback"])
                groups["never" if n == 0 else "always" if n >= len(vs) else "partly"].append(vs)
    return groups


DATA = {key: analyse(key, camp) for key, (camp, _) in BACKBONES.items()}


def pct(a, b):
    return f"{100 * a / b:.0f}" if b else "--"


def write(name, caption, label, colspec, header, body, note="", env="table*", resize=True):
    lines = ["% !TEX root = ../paper-2026-agentic-automl-main.tex",
             "% Generated by tables/generate_audit_tables.py -- do not edit by hand.",
             f"\\begin{{{env}}}[t]", "    \\centering", f"    \\caption{{{caption}}}", f"    \\label{{{label}}}",
             "    " + ("" if resize else "% ") + "\\resizebox{\\linewidth}{!}{", f"    \\begin{{tabular}}{{{colspec}}}",
             "        \\hline", f"        {header} \\\\", "        \\hline"]
    lines += [f"        {line}" for line in body]
    lines += ["        \\hline", "    \\end{tabular}", "    }" if resize else "    % }"]
    if note:
        lines += [f"    \\par\\smallskip\\footnotesize {note}"]
    lines += [f"\\end{{{env}}}", ""]
    (OUT / f"{name}.tex").write_text("\n".join(lines))


# Reference configuration: plan fidelity per dataset (effectiveness analysis).
body = []
for ds, name in DATASETS.items():
    cells = []
    for key in BACKBONES:
        p = DATA[key]["per_dataset"][ds]
        cells += [f"{p['clean']}/{p['runs']}", pct(p["deviating"], p["versions"]),
                  pct(p["kinds"]["unplanned"], p["versions"]), pct(p["kinds"]["hyperparameter"], p["versions"])]
    body.append(f"{name} & " + " & ".join(cells) + " \\\\")
body.append("\\hline")
cells = []
for key in BACKBONES:
    r = DATA[key]["baseline"]
    cells += [f"{r['clean_winners']}/{RUNS}", pct(r["deviating"], r["versions"]),
              pct(r["kinds"]["unplanned"], r["versions"]), pct(r["kinds"]["hyperparameter"], r["versions"])]
body.append("All & " + " & ".join(cells) + " \\\\")
write("audit-reference",
      "Plan fidelity of the reference configuration, from the static audit of the generated code: "
      "selected models with no detected deviation from their plan, and share of audited code versions deviating from it, "
      "by kind of deviation.",
      "tab:audit-reference", "lcccc|cccc",
      " & \\multicolumn{4}{c|}{\\textit{Gemini 2.5 Flash}} & \\multicolumn{4}{c}{\\textit{Gemini 3.1 Flash Lite}} \\\\\n"
      "        Dataset & Faithful sel. & Dev.\\ (\\%) & Unpl.\\ (\\%) & Hyp.\\ (\\%) & Faithful sel. & Dev.\\ (\\%) & Unpl.\\ (\\%) & Hyp.\\ (\\%)",
      body,
      note="Faithful sel.: runs whose selected model has no detected deviation, out of five. "
           "Dev.: code versions with at least one deviation, among the distinct versions registered and resolved by the audit. "
           "Unpl.: versions containing a component absent from the plan. Hyp.: versions passing a hyper-parameter value other than the planned one. "
           "No version reorders the planned steps; the other kinds of deviation "
           "(planned learner of the wrong task, planned component missing from the code) occur only with \\textit{Gemini 3.1 Flash Lite} on Ames Housing.",
      resize=False)

# All conditions: specification compliance, plan fidelity, and coverage (variation study).
body = []
for key, (_, label) in BACKBONES.items():
    body.append(f"\\multicolumn{{7}}{{l}}{{\\textit{{{label}}}}} \\\\")
    for cond, name in CONDITIONS.items():
        r = DATA[key][cond]
        body.append(f"{name} & {r['plan_bad_runs']}/{RUNS} & {r['spec_bad_winners']}/{r['winners']} & "
                    f"{r['deviating_winners']}/{r['winners']} & {pct(r['deviating'], r['versions'])} & "
                    f"{r['structures']:.1f} & {r['configs']:.1f} \\\\")
    body.append("\\hline")
write("audit-conditions",
      "Specification compliance, plan fidelity, and search coverage per configuration and \\ac{LLM} (RQ1--RQ4), "
      "from the static audit of the generated code, over nine datasets and five repetitions (45 runs per row).",
      "tab:audit-conditions", "lcccccc",
      "Configuration & Plan viol.\\ spec & Sel.\\ viol.\\ spec & Sel.\\ dev.\\ plan & Versions dev.\\ plan (\\%) & Structures/run & Assignments/run",
      body[:-1],
      note="Plan viol.\\ spec: runs in which at least one planned pipeline violates the configuration's specification. "
           "Sel.\\ viol.\\ spec: selected models whose implemented pipeline (planned components, minus missing ones, plus unplanned ones) violates it. "
           "Sel.\\ dev.\\ plan: selected models with at least one detected deviation from their plan; the denominators count runs with a selected model. "
           "Versions dev.\\ plan: share of the distinct audited code versions deviating from their plan. "
           "Structures and assignments: distinct pipeline structures and (structure, hyper-parameter) assignments with at least one successful fit, per run.")

# Judge verdicts vs audit, without semantic retry.
body = []
for g, name in (("never", "Never rejected"), ("partly", "Partly rejected"), ("always", "Always rejected")):
    cells = []
    for key in BACKBONES:
        P = DATA[key]["judge"][g]
        vs = [v for p in P for v in p]
        cells += [str(len(P)), str(len(vs)), pct(sum(v[0] for v in vs), len(vs)), pct(sum(v[1] for v in vs), len(vs))]
    body.append(f"{name} & " + " & ".join(cells) + " \\\\")
write("audit-judge",
      "Judge verdicts versus static audit in the variant without semantic retry, where rejected code is executed and registered.",
      "tab:audit-judge", "lcccc|cccc",
      " & \\multicolumn{4}{c|}{\\textit{Gemini 2.5 Flash}} & \\multicolumn{4}{c}{\\textit{Gemini 3.1 Flash Lite}} \\\\\n"
      "        Pipelines & Pip. & Vers. & Dev.\\ (\\%) & Unpl.\\ (\\%) & Pip. & Vers. & Dev.\\ (\\%) & Unpl.\\ (\\%)",
      body,
      note="Pipelines are grouped by the judge's verdicts on their code: never rejected, rejected at least as many times as they have registered versions "
           "(always), or in between (partly); verdicts are logged per pipeline, so the grouping is approximate for the latter two. "
           "Dev.: share of versions deviating from the plan. Unpl.: share containing an unplanned component.",
      env="table")

# Figure: plan fidelity and coverage per condition.
import matplotlib  # noqa: E402
import matplotlib.ticker  # noqa: E402

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

PURPLE, GREEN, INK, MUTED, GRID = "#414487", "#35b779", "#0b0b0b", "#52514e", "#e4e3df"  # viridis(0.2), viridis(0.7)
plt.rcParams.update({
    "font.family": "STIXGeneral", "mathtext.fontset": "stix", "font.size": 8,
    "axes.edgecolor": MUTED, "axes.labelcolor": INK, "xtick.color": MUTED, "ytick.color": MUTED,
    "axes.spines.top": False, "axes.spines.right": False, "legend.frameon": False,
})
fig, (a, b) = plt.subplots(1, 2, figsize=(3.4, 2.3), sharey=True, gridspec_kw={"wspace": 0.12})
ys = list(range(len(CONDITIONS)))[::-1]
for i, (key, (_, label)) in enumerate(BACKBONES.items()):
    colour, off = (PURPLE, 0.18) if i == 0 else (GREEN, -0.18)
    for y, cond in zip(ys, CONDITIONS):
        r = DATA[key][cond]
        a.barh(y + off, 100 * r["deviating"] / r["versions"], height=0.34, color=colour, edgecolor="white", linewidth=1,
               label=label if y == ys[0] else None)
        b.barh(y + off, r["structures"], height=0.34, color=colour, edgecolor="white", linewidth=1)
a.set_yticks(ys, list(CONDITIONS.values()))
a.set_xlabel("Code versions deviating\nfrom their plan (%)")
b.set_xlabel("Structures fitted per run\n(log scale)")
b.set_xscale("log")
b.set_xlim(0.3, 40)
b.set_xticks([1, 3, 10, 30], ["1", "3", "10", "30"])
b.xaxis.set_minor_locator(matplotlib.ticker.NullLocator())
for ax in (a, b):
    ax.xaxis.grid(True, color=GRID, linewidth=0.6)
    ax.set_axisbelow(True)
a.legend(loc="lower center", bbox_to_anchor=(1.0, 1.0), ncol=2, fontsize=7, handlelength=1.2)
FIGURES = OUT.parent / "figures" / "campaign"
FIGURES.mkdir(parents=True, exist_ok=True)
fig.savefig(FIGURES / "plan-fidelity.pdf", bbox_inches="tight")
plt.close(fig)

# Summary for the text.
for key in BACKBONES:
    print("==", key, "instance audit statuses:", dict(DATA[key]["coverage"]))
    for cond in CONDITIONS:
        r = DATA[key][cond]
        print(f"  {cond:30s} planbad {r['plan_bad_runs']:2d} selspec {r['spec_bad_winners']:2d}/{r['winners']} "
              f"seldev {r['deviating_winners']:2d} clean {r['clean_winners']:2d} undet {r['undetermined']} "
              f"versions {r['deviating']}/{r['versions']} kinds {dict(r['kinds'])} struct {r['structures']:.1f} conf {r['configs']:.1f}")
