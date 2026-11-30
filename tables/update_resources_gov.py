"""Update Table 5's winning-violation column and remove W/T/B, rechecking resource values.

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
LABELS = {"Reference": "reference", "Poor spec.": "poor", "Specific spec.": "specific",
          "No CSP": "no_csp", r"No sem.\ retry": "no_semantic_retry", r"No run.\ retry": "no_runtime_retry"}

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
             r"    \caption{Behavior of \ourapproach{} under ablation and specification variation (G3.1). Done: runs with an eligible winning model. Compl./Failed/T/O: final pipeline-status totals. All viol.: confirmed specification-violating pipeline instances, counted once across all evaluated code versions and hyper-parameter assignments. Win. viol.: specification-violating winners. Pen. win.: winning violations actually assigned zero in PA. PA: the predictive-performance value plotted in \Cref{fig:ablation-radar,fig:specification-radar}.}",
             r"    \label{tab:variation-resources}", r"    \footnotesize",
             r"    \setlength{\tabcolsep}{2pt}",r"    \resizebox{\linewidth}{!}{",
             r"    \begin{tabular}{lcccccccc}",r"        \hline",
             r"        Configuration & Done & Compl. & Failed & T/O & All viol. & Win. viol. & Pen. win. & PA (\%) \\",
             r"        \hline",*preserved]
    order=[("Reference","reference"),("No CSP","no_csp"),(r"No sem.\ retry","no_semantic_retry"),(r"No run.\ retry","no_runtime_retry"),("Poor spec.","poor"),("Specific spec.","specific")]
    for label,condition in order:
        rows=[r for r in winners["winners"] if r["condition"]==condition]
        outcomes=collections.Counter(r["outcome"] for r in rows)
        assert not outcomes["undetermined"]
        done,statuses,_=resources(age_root,"g31",condition)
        counts=overall[condition];m=metrics[f"ageml/{condition}/g31"]
        assert done==len(rows)
        assert sum(statuses.values())==counts["total_pipelines"]
        assert counts["confirmed_violating"]>=outcomes["confirmed_violation"]
        pa=f"{m['plotted_performance']:.2f}"+(r"$^{*}$" if m["plotted_performance_specification_adjusted"] else "")
        penalised=outcomes["confirmed_violation"] if m["plotted_performance_specification_adjusted"] else 0
        cells=[label,f"{done}/45",str(statuses["COMPLETED"]),str(statuses["FAILED"]),str(statuses["TIMED_OUT"]),r"$\geq "+f"{counts['confirmed_violating']}/{counts['total_pipelines']}"+"$",f"{outcomes['confirmed_violation']}/{len(rows)}",f"{penalised}/{len(rows)}",pa]
        lines.append("        "+" & ".join(cells)+r" \\")
        if condition in ["reference","no_runtime_retry"]:lines.append(r"        \hline")
    lines += [r"        \hline",r"    \end{tabular}","    }",
              r"    \par\smallskip\footnotesize All-violation counts are lower bounds: unparseable, unsupported or missing code is not counted as conforming. Unresolved pipeline instances (in row order): 824, 5, 824, 995, 834, 655. Overall counts cover all attempts. Pen. win. counts only winners actually zeroed in PA; a zero penalty does not establish specification compliance. $^{*}$Only No CSP and No semantic retry use the specification penalty; reference and other scores remain unadjusted, as in the radar charts. Done counts models, not pipeline statuses.",r"\end{table}"]
    # Build the unresolved coverage note from the evidence, never a hard-coded snapshot.
    unresolved=", ".join(str(overall[c]["unresolved"]) for _,c in order)
    lines=[line.replace("824, 5, 824, 995, 834, 655",unresolved) for line in lines]
    result="\n".join(lines)+"\n"
    assert path.read_bytes()==raw,"Table changed during update"
    path.write_bytes(result.replace("\n",newline).encode())

if __name__ == "__main__":
    main()
