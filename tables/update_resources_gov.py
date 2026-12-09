"""Regenerate Table 5 (tables/resources-gov1.tex) from the campaign evidence, rechecking resource values.

Run both check_winning_specifications.py commands first; this script reads their
per-winner JSON findings. It does not execute experiments or rewrite other tables.
"""
import argparse
import collections
import csv
import statistics
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

def resources(age_root, llm, condition):
    campaigns = {"g25": "gemini25-flash-hamlet-cv-w8-storage", "g31": "gemini31-flash-lite-hamlet-cv-w8-storage"}
    folders = {"reference": "baseline", "poor": "specification-poor", "specific": "specification-specific",
               "no_csp": "no-csp", "no_semantic_retry": "validation-no-semantic-retry", "no_runtime_retry": "validation-no-execution-retry"}
    counts = collections.Counter(); winners = 0; times = []
    for rep in range(1, 6):
        run = age_root / "experiments/results" / campaigns[llm] / folders[condition] / f"run-{rep}/ageml-evaluation-v3"
        for row in csv.DictReader((run / "results.csv").open()):
            winners += row["Status"] == "completed" and bool(row["Search CV Score (selection; not independent test)"])
            hours, minutes, seconds = (float(x) for x in row["Actual Time"].split(":"))
            times.append(60 * hours + minutes + seconds / 60)
            root = run / "protocol" / row["Dataset"] / row["Resume Identity"]
            selections = [path for path in root.rglob("selection.json") if json.loads(path.read_text()).get("run_identity") == row["Run Identity"]]
            assert len(selections) == 1, (llm, condition, row["Dataset"], rep)
            counts.update(record["status"] for record in json.loads((selections[0].parent / "exploration_failures.json").read_text()))
    assert len(times) == 45
    return winners, counts, statistics.mean(times)

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--age-ml", default="../age-ml")
    args = parser.parse_args()
    age_root = Path(args.age_ml).resolve()
    winners = json.loads((ROOT / "figures/campaign/winning-specification-checks.json").read_text())
    overall = json.loads((ROOT / "figures/campaign/pipeline-specification-checks.json").read_text())["summary"]
    metrics = json.loads((ROOT / "figures/campaign/radar-metrics.json").read_text())
    path = ROOT / "tables/resources-gov1.tex"
    raw = path.read_bytes(); text = raw.decode().replace("\r\n", "\n")
    newline = "\r\n" if b"\r\n" in raw else "\n"
    old_lines = text.splitlines()
    start = next(i for i,line in enumerate(old_lines) if "G2.5" in line and r"\multicolumn" in line)
    end = next(i for i,line in enumerate(old_lines[start:],start) if line.lstrip().startswith("Reference &"))
    preserved = [line for line in old_lines[max(0,start-1):end] if line.lstrip().startswith("%")]
    lines = [r"% !TEX root = ../paper-2026-agentic-automl-main.tex",
             r"% Updated by tables/update_resources_gov.py; G2.5 remains commented out.",
             r"\begin{table}[t]", r"    \centering",
             r"    \caption{\gthreeone{} ablation and specification variants. Eligible counts runs with a winner within the budget, out of 5 runs per 9 datasets; for No \acs{CSP} and No semantic retry, winners with a violation detected by the post-hoc check are also excluded. The next three columns count completed, failed, and timed-out pipeline records. Finally, $\nu$ is the average predictive performance; $^{*}$winners with a detected violation count as zero.}",
             r"    \label{tab:variation-resources}", r"    \footnotesize",
             r"    \setlength{\tabcolsep}{2pt}",r"    \resizebox{\linewidth}{!}{",
             r"    \begin{tabular}{l|c|ccc|c|}",r"        \hline",
             r"        Configuration & Eligible winners $\uparrow$ & \#Pip. Compl. $\uparrow$  & \#Pip. Failed $\downarrow$ & \#Pip. TO $\downarrow$ & $\nu \uparrow$ \\",
             r"        \hline",*preserved]
    order=[("Reference","reference"),(r"No \acs{CSP}","no_csp"),(r"No sem.\ retry","no_semantic_retry"),(r"No run.\ retry","no_runtime_retry"),("Poor spec.","poor"),("Specific spec.","specific")]
    # Only No CSP and No semantic retry exclude/penalise winners flagged by the post-hoc check.
    data=[]
    for label,condition in order:
        rows=[r for r in winners["winners"] if r["condition"]==condition]
        outcomes=collections.Counter(r["outcome"] for r in rows)
        assert not outcomes["undetermined"]
        done,statuses,_=resources(age_root,"g31",condition)
        counts=overall[condition];m=metrics[f"ageml/{condition}/g31"]
        assert done==len(rows)
        assert sum(statuses.values())==counts["total_pipelines"]
        adjusted=m["plotted_performance_specification_adjusted"]
        assert adjusted==(condition in ("no_csp","no_semantic_retry"))
        eligible=done-(outcomes["confirmed_violation"] if adjusted else 0)
        data.append((label,condition,[eligible,statuses["COMPLETED"],statuses["FAILED"],statuses["TIMED_OUT"],round(m["plotted_performance"]/100,2)],adjusted))
    best=[max,max,min,min,max]
    tops=[best[k](d[2][k] for d in data) for k in range(5)]
    bold=lambda k,v,txt: r"\textbf{"+txt+"}" if v==tops[k] else txt
    for label,condition,vals,adjusted in data:
        cells=[label,bold(0,vals[0],f"{vals[0]}/45"),*(bold(k,vals[k],str(vals[k])) for k in (1,2,3)),
               bold(4,vals[4],f"{vals[4]:.2f}")+(r"$^{*}$" if adjusted else "")]
        lines.append("        "+" & ".join(cells)+r" \\")
        if condition in ["reference","no_runtime_retry"]:lines.append(r"        \hline")
    lines += [r"        \hline",r"    \end{tabular}","    }",r"\end{table}"]
    result="\n".join(lines)+"\n"
    assert path.read_bytes()==raw,"Table changed during update"
    path.write_bytes(result.replace("\n",newline).encode())

if __name__ == "__main__":
    main()
