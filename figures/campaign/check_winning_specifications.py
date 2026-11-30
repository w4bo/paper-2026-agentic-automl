"""Recheck only hash-verified winning pipelines against their effective specifications.

Usage: python figures/campaign/check_winning_specifications.py --age-ml ../age-ml
Generated code is parsed by AGE-ML's conservative symbolic AST interpreter; it is
never imported or executed. The output records source/spec/checker hashes and
concrete findings, separately from runtime LLM-judge verdicts.
"""
import argparse
import ast
import collections
import csv
import hashlib
import itertools
import json
import math
from pathlib import Path
import sys

import yaml

CONDITIONS = {
    "reference": "baseline", "no_csp": "no-csp",
    "no_semantic_retry": "validation-no-semantic-retry",
    "no_runtime_retry": "validation-no-execution-retry",
    "poor": "specification-poor", "specific": "specification-specific",
}

def sha(raw):
    return hashlib.sha256(raw).hexdigest()

def step_condition(condition, present):
    if "step" not in condition:
        return False  # Dataset conditions selecting classification/regression are checked explicitly.
    target = condition["step"]
    return target in {s for s, _ in present} if isinstance(target, str) else all((s, c) in present for s, c in target.items())

def inspect_source(source, parameters, numeric, categorical, dataset, task, specification, h):
    allowed = {}
    for step, entry in specification["pipeline"]["steps"].items():
        for item in entry["candidates"]:
            candidate, attributes = (item, {}) if isinstance(item, str) else next(iter(item.items()))
            allowed[h.CLASSES[candidate]] = (step, candidate, (attributes or {}).get("params", {}))
    try:
        model = h.Factory(source, numeric, categorical, parameters, dataset).run()
        nodes = list(h.graph_nodes(model))
        paths = h.graph_paths(model)
    except Exception as error:
        return [], ["Unsupported returned model: " + str(error)]
    present = {(allowed[n.name][0], allowed[n.name][1]) for n in nodes if n.name in allowed}
    steps = {s for s, _ in present}
    violations, unresolved = [], []
    for node in nodes:
        if node.name not in allowed:
            violations.append(dict(type="undeclared_component", component=node.name, line=node.line))
            continue
        values = dict(zip(h.POSARGS.get(node.name, []), node.args))
        values.update(node.kwargs)
        for parameter, domain in allowed[node.name][2].items():
            key = h.ALIASES.get(parameter, parameter)
            observed = values.get(key, h.DEFAULTS.get(node.name, {}).get(key, h.Missing("No verified default")))
            if isinstance(observed, (h.Missing, h.Symbol, h.Node)):
                unresolved.append(node.name + "." + key)
            elif not any(h.norm(observed) == h.norm(v) for v in domain):
                violations.append(dict(type="parameter_outside_specification", component=node.name, parameter=key, allowed=domain, observed=observed, line=node.line))
    if task not in steps or ({"classification", "regression"} - {task}) & steps:
        violations.append(dict(type="task_mismatch"))
    for step, entry in specification["pipeline"]["steps"].items():
        if entry.get("mandatory", False) and step not in steps:
            violations.append(dict(type="missing_mandatory_step", step=step))
    for rule in specification["constraints"]:
        if step_condition(rule["if"], present):
            for key, prohibited in [("require", False), ("forbid", True)]:
                for target in rule.get(key, []):
                    occurs = target in steps if isinstance(target, str) else all((s, c) in present for s, c in target.items())
                    if occurs == prohibited:
                        violations.append(dict(type=key + "_violation", target=target))
    for path in paths:
        order = [allowed[n.name][0] for n in path if n.name in allowed]
        for rule in specification["ordering"]:
            pairs = itertools.combinations(rule["sequence"], 2) if "sequence" in rule else [(rule["before"], rule["after"])]
            for before, after in pairs:
                if before in order and after in order and order.index(before) >= order.index(after):
                    violations.append(dict(type="ordering_violation", before=before, after=after))
    return violations, unresolved

def recheck(age_root, llm="g31"):
    sys.dont_write_bytecode = True
    sys.path.insert(0, str(age_root / "scripts"))
    import _compliance_checks as h
    campaigns = {"g25": "gemini25-flash-hamlet-cv-w8-storage", "g31": "gemini31-flash-lite-hamlet-cv-w8-storage"}
    base = age_root / "experiments/results" / campaigns[llm]
    campaign = json.loads((base / "campaign.json").read_text())
    general = age_root / campaign["config"]["specification"]
    assert sha(general.read_bytes()) == campaign["base_specification_sha256"]
    checked_specs, winners = {}, []
    for condition, directory in CONDITIONS.items():
        for rep in range(1, 6):
            run = base / directory / f"run-{rep}/ageml-evaluation-v3"
            for result in csv.DictReader((run / "results.csv").open()):
                score = result.get("Search CV Score (selection; not independent test)")
                if result["Status"] != "completed" or not score or not math.isfinite(float(score)):
                    continue
                ds = result["Dataset"]
                spec_path = base / "specifications/poor.yml" if condition == "poor" else base / f"specifications/specific/{ds}.yml" if condition == "specific" else general
                relative_spec = spec_path.relative_to(age_root).as_posix()
                raw = spec_path.read_bytes()
                if spec_path != general:
                    key = spec_path.relative_to(base / "specifications").as_posix()
                    assert sha(json.dumps(raw.decode(), sort_keys=True, separators=(",", ":"), allow_nan=False).encode()) == campaign["generated_specifications"][key]
                checked_specs[relative_spec] = sha(raw)
                specification = yaml.safe_load(raw)
                protocol_root = run / "protocol" / ds / result["Resume Identity"]
                selections = [(path, json.loads(path.read_text())) for path in protocol_root.rglob("selection.json")]
                selections = [(path, record) for path, record in selections if record.get("run_identity") == result["Run Identity"] and record.get("selected")]
                assert len(selections) == 1, (condition, ds, rep, "ambiguous selection")
                selection_path, selection = selections[0]
                protocol = selection_path.parent
                selected = selection["selected"]
                artifact = run / "artifacts" / ds / result["Resume Identity"] / "best_run/code.py"
                source = artifact.read_bytes().replace(b"\r\n", b"\n").decode()
                assert sha(source.encode()) == selected["code_sha256"]
                trials = [r for r in csv.DictReader((protocol / "validation_candidates.csv").open()) if r["candidate_key"] == selected["candidate_key"] and r["code_sha256"] == selected["code_sha256"]]
                assert len(trials) == 1
                parameters = ast.literal_eval(trials[0]["hyperparameters"])
                violations, unresolved = inspect_source(source, parameters, int(result["Numeric Features"]), int(result["Discrete Features"]), ds, result["Problem"], specification, h)
                runtime = [r for r in json.loads((protocol / "exploration_failures.json").read_text()) if str(r["pipeline_id"]) == str(selected["pipeline_id"])]
                assert len(runtime) == 1
                winners.append(dict(condition=condition, dataset=ds, repetition=rep, run_identity=selection["run_identity"], candidate_key=selected["candidate_key"], pipeline_id=selected["pipeline_id"], code_sha256=selected["code_sha256"], source=artifact.relative_to(age_root).as_posix(), specification=relative_spec, original_score=float(score), outcome="confirmed_violation" if violations else "undetermined" if unresolved else "no_detected_violation", violations=violations, unresolved=unresolved, runtime_rejection_in_history=bool(runtime[0]["semantic_feedback"])))
    return dict(model="G2.5" if llm == "g25" else "G3.1", llm=llm, checker_files={p:sha((age_root / "scripts" / p).read_bytes()) for p in ["_compliance_checks.py", "_compliance_static.py"]}, specification_hashes=checked_specs, limitations="Checks supported returned structures, parameter domains, task, precedence and step require/forbid rules; no behavioral, leakage or numerical-correctness proof. Dataset-conditioned checks are limited to task compatibility. No-detected-violation is not proof of full correctness. No-CSP is checked against the reference specification; other variants use their own effective specification.", winners=winners)

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--age-ml", default="../age-ml")
    parser.add_argument("--llm", choices=["g25", "g31"], default="g31")
    parser.add_argument("--output", default="figures/campaign/winning-specification-checks.json")
    args = parser.parse_args()
    report = recheck(Path(args.age_ml).resolve(), args.llm)
    Path(args.output).write_text(json.dumps(report, indent=1, sort_keys=True), encoding="utf-8")
    for condition in CONDITIONS:
        rows = [r for r in report["winners"] if r["condition"] == condition]
        print(condition, len(rows), dict(collections.Counter(r["outcome"] for r in rows)))

if __name__ == "__main__":
    main()
