# Extracted results and reproduction

Extraction date: 27 November 2026. This note records the data and decisions used for the current paper tables and radar charts. No new ML experiments or LLM evaluations were run.

## Source provenance

- AGE-ML checkout: `../age-ml`, commit `395b541b90ca902bc1d149c9aef58537596b55ac`.
- MLZero benchmark checkout: `../experiments-ageml-mlzero-benchmark`, commit `6aca40e761b250cc60ee9bba058f7b12b3bc74ca`.
- Paper base commit: `1bf1bfc4c460ee6697b69de7c465089a51caa227`; current table/chart changes are local and uncommitted.
- AGE-ML campaigns: `gemini25-flash-hamlet-cv-w8-storage` and `gemini31-flash-lite-hamlet-cv-w8-storage` under `experiments/results/`.
- Six configurations per LLM, nine datasets, five repetitions: 270 run records per LLM. Eligible winners: 257 for G2.5 and 259 for G3.1.

**Actual numeric score provenance:** the 540 AGE-ML CSV rows use `Evaluation Protocol = hamlet_cv`. Scores are read from `Search CV Score (selection; not independent test)`. All 540 corresponding `Test-set Score (validation-selected)` fields are empty. These extracted numbers are selection-CV scores; this extraction does not establish independent-test performance. The manuscript has holdout/test wording that requires reconciliation with this source evidence before those claims can be certified.

## Table 5: corrected meaning and extracted results

`W/T/B` is removed. The old `Rej./run` was the mean number of runtime LLM-judge rejections across all pipelines, including attempts later repaired. It was not a count of nonconforming winners.

The replacement `Viol. winners` is the count of selected winning implementations with a confirmed specification violation, divided by the number of eligible winners. This uses the same strict checker as the starred radar values. There were no undetermined winners in these rechecks.

| LLM | Configuration | Eligible winners | Confirmed specification violations | No detected violation |
|---|---|---:|---:|---:|
| G2.5 | Reference | 45/45 | 13/45 | 32 |
| G2.5 | Poor specification | 44/45 | 10/44 | 34 |
| G2.5 | Specific specification | 45/45 | 13/45 | 32 |
| G2.5 | No CSP | 39/45 | 9/39 | 30 |
| G2.5 | No semantic retry | 45/45 | 17/45 | 28 |
| G2.5 | No runtime retry | 39/45 | 10/39 | 29 |
| G3.1 | Reference | 45/45 | 20/45 | 25 |
| G3.1 | Poor specification | 44/45 | 10/44 | 34 |
| G3.1 | Specific specification | 45/45 | 15/45 | 30 |
| G3.1 | No CSP | 45/45 | 35/45 | 10 |
| G3.1 | No semantic retry | 45/45 | 20/45 | 25 |
| G3.1 | No runtime retry | 35/45 | 25/35 | 10 |

Completion, failure and timeout totals are now re-extracted from each run's matching `selection.json` directory and its sibling `exploration_failures.json`, including nested resumed-run records. Wall time is re-extracted from `Actual Time`; winner counts are cross-checked against the specification reports.

Two legacy counts were corrected:

- G2.5 No CSP: completed **42 -> 43**; `43 + 1 failed + 1 timed out = 45`.
- G2.5 No runtime retry: completed/failed/timed out **230/1026/64 -> 237/1046/67**; the corrected total is 1350 (30 pipelines x 45 runs).

`Done` counts runs with an eligible winner; it is not the sum of pipeline statuses. In G2.5 No CSP, six completed pipelines produced no eligible winner, while two runs with a failed/timed-out final pipeline still had an eligible winner recorded. Thus Done is 39/45 although the 45 pipeline outcomes are 43 completed, one failed and one timed out. In G3.1 No CSP, 40 completed and five timed-out pipelines coexist with 45 eligible winners. These observations are about the recorded artifacts, not a fresh independent-test validation.

Final pipeline-status counts are different from the CSV `Actual Pipelines` field. For example, G2.5 reference has 1134 COMPLETED status records but an `Actual Pipelines` sum of 1120; those quantities must not be substituted for one another.

Full resource extraction used in Table 5:

| LLM | Configuration | Done | Completed | Failed | Timed out | Violating winners | Wall (min/run) |
|---|---|---:|---:|---:|---:|---:|---:|
| G2.5 | Reference | 45/45 | 1134 | 0 | 216 | 13/45 | 36.6 |
| G2.5 | Poor spec. | 44/45 | 1052 | 0 | 298 | 10/44 | 33.8 |
| G2.5 | Specific spec. | 45/45 | 1102 | 0 | 38 | 13/45 | 23.2 |
| G2.5 | No CSP | 39/45 | 43 | 1 | 1 | 9/39 | 9.9 |
| G2.5 | No sem. retry | 45/45 | 1121 | 0 | 229 | 17/45 | 32.8 |
| G2.5 | No run. retry | 39/45 | 237 | 1046 | 67 | 10/39 | 22.6 |
| G3.1 | Reference | 45/45 | 1151 | 0 | 199 | 20/45 | 34.3 |
| G3.1 | Poor spec. | 44/45 | 1086 | 4 | 260 | 10/44 | 34.0 |
| G3.1 | Specific spec. | 45/45 | 1089 | 0 | 51 | 15/45 | 19.4 |
| G3.1 | No CSP | 45/45 | 40 | 0 | 5 | 35/45 | 16.1 |
| G3.1 | No sem. retry | 45/45 | 1125 | 1 | 224 | 20/45 | 32.9 |
| G3.1 | No run. retry | 35/45 | 100 | 1235 | 15 | 25/35 | 14.9 |

The paper now says that the radar charts **complement** Table 5; they do not simply summarise its columns.

## Winning-pipeline check: exact process

1. Locate each completed run with a finite selected score. Use only its already selected winner; never substitute another pipeline.
2. Resolve `selection.json` recursively below the dataset/resume directory and require an exact match to the CSV `Run Identity`. Some G2.5 resumed records are nested one directory deeper.
3. Read `artifacts/<dataset>/<resume>/best_run/code.py`; normalise CRLF to LF and require its SHA-256 to equal the selected code hash.
4. Find exactly one candidate-ledger record matching both `candidate_key` and `code_sha256`; read the fitted hyperparameter assignment from that record.
5. Verify the general specification against the frozen campaign SHA-256. Verify generated poor/specific specifications using the campaign's JSON-string hashing convention (`json.dumps(text, sort_keys=True, separators=(",", ":"), allow_nan=False)`).
6. Parse the returned model symbolically with AGE-ML's conservative AST interpreter. Do not import or execute generated code or load fitted models. Inspect reachable components, each component's declared parameter domains, partial ordering, mandatory steps, and step-based require/forbid rules. Dataset-conditioned checks here are limited to classification/regression task compatibility.
7. Reference and retry variants use the general specification; poor and specific configurations use their own effective specifications. No CSP receives no specification during generation but is checked afterwards against the reference specification.
8. A detected violation is `confirmed_violation`; unresolved checks without a confirmed violation are `undetermined`; resolved checks with no detected violation are `no_detected_violation`. The latter does not certify behavioral correctness, absence of leakage, numerical equivalence, or arbitrary unsupported constructs.

No parameter-name exemptions are applied: an out-of-domain `max_iter` remains a violation even when multiple components receive the same flat argument name. This is stricter than historical summaries that excluded such mismatches.

Reports retain the winning-code hash, run identity, candidate key, effective-specification hash, checker-module hashes and concrete findings. The result files are `figures/campaign/winning-specification-checks-g25.json` and `figures/campaign/winning-specification-checks.json` (G3.1).

## G3.1 no-semantic-retry findings

| Dataset | Confirmed violations | Examples |
|---|---:|---|
| Texture | 5/5 | `IterativeImputer.max_iter=300` outside `[10]`; `MLPClassifier.max_iter=1000` outside `[300]`. |
| Adult | 5/5 | Undeclared `OneHotEncoder`; out-of-domain imputer iterations. |
| California Housing | 5/5 | Undeclared encoding and categorical imputation strategy outside the declared domains. |
| Ames Housing | 5/5 | Undeclared encoding and discretisation forbidden for the implemented linear learner. |
| Wilt, Madelon, HAR, MNIST_784, Auto MPG | 0/25 | No violation detected by the supported checks. |

Total: 20/45 confirmed violations, although runtime feedback summaries record no semantic rejection for any of these 45 winning pipelines. Judge acceptance and specification consistency are distinct. The reference also has 20/45 confirmed violations; 39/45 winning-code hashes are identical between reference and no-semantic-retry.

## Predictive-performance formula and plotting policy

Raw winner performance is `nu = BA` for classification and `nu = max(0, 1 - RMSE / RMSE_0)` for regression. `RMSE_0` is computed by the existing radar generator as the ten-fold error of the training-fold-mean predictor. Only the winning pipeline of each run contributes. Average successful winners within each dataset, then average datasets equally, and multiply by 100 for the displayed percentage.

For the specification check, set a winner's `nu` to zero if its implementation has a confirmed specification violation; otherwise retain its real normalised performance. Do not penalise the entire configuration, average all explored pipelines, or infer final invalidity from a past repaired judge rejection.

**Current author-selected plotting policy:** apply this penalty only to **No CSP** and **No semantic retry** in the G3.1 ablation chart. Keep the reference, no-runtime-retry, poor and specific curves at their original unadjusted values. The starred curves and caption disclose this mixed policy. It is not a uniform specification-adjusted performance ranking. The raw performance tables and Figure 6 are unchanged.

| G3.1 configuration | Raw winner performance (%) | Plotted performance (%) | Plotted penalty |
|---|---:|---:|---|
| Reference | 80.39 | 80.39 | None |
| Poor specification | 77.16 | 77.16 | None |
| Specific specification | 80.04 | 80.04 | None |
| No CSP | 74.84 | 19.29 | Specification check |
| No semantic retry | 80.37 | 49.40 | Specification check |
| No runtime retry | 72.41 | 72.41 | None |

The other radar axes retain their definitions: reliability counts runs producing a model; repeatability is `100*(1-2*mean_dataset_population_SD)` over successful runs with at least two scores per dataset; cross-LLM consistency uses the mean dataset-wise difference between LLM means (missing models count as zero in those means); explored alternatives is `100*min(1,n/30)`, where `n` counts successfully evaluated pipeline alternatives once per pipeline, not hyperparameter trials. Thirty is a common normalisation reference, not MLZero's executed iteration cap.

## Reproduction

Use Python 3.12 or newer with PyYAML, NumPy and Matplotlib installed. The adjacent AGE-ML and MLZero checkouts and campaign artifacts above are required. Verify the code/specification hashes recorded in the JSON outputs if using another checkout.

Run from the paper repository root:

```powershell
python figures/campaign/check_winning_specifications.py --age-ml ../age-ml --llm g25 --output figures/campaign/winning-specification-checks-g25.json
python figures/campaign/check_winning_specifications.py --age-ml ../age-ml --llm g31 --output figures/campaign/winning-specification-checks.json
python figures/campaign/summarise_pipeline_specifications.py --age-ml ../age-ml
python tables/update_resources_gov.py
python figures/campaign/generate_radars.py --age-ml ../age-ml --mlzero ../experiments-ageml-mlzero-benchmark
latexmk -pdf -interaction=nonstopmode -halt-on-error paper-2026-agentic-automl-main.tex
```

`tables/update_resources_gov.py` regenerates the visible G3.1 Table 5, preserves the commented G2.5 block, and includes overall violations, winning violations, actually penalised winners, and the exact plotted PA. It checks winner denominators against Done and re-extracts final-status values from identity-matched runtime summaries. The latest display omits wall time; wall times remain in the underlying extraction above. Re-running it is idempotent. The legacy broad table generators do not implement this targeted update.

`generate_radars.py` reads the G3.1 findings, verifies each winning-code hash and original score, and writes the three radar PDFs plus `radar-metrics.json`. The JSON distinguishes `performance`, `specification_adjusted_performance`, `plotted_performance` and `plotted_performance_specification_adjusted`; do not confuse an internally computed adjusted score with the author-selected displayed reference value.

Render the compiled pages containing Table 5 and the radars and check column widths, labels, missing references and clipping. Compilation currently retains pre-existing duplicate acronym-reference warnings.

Extraction environment: Python 3.14.7, PyYAML 6.0.3, NumPy 2.5.3, Matplotlib 3.11.2.

## Latest Table 5 / Figure 7a alignment

The current visible Table 5 contains G3.1 only. G2.5 stays commented. The historical G2.5 data above are retained for provenance, not displayed. Chart titles no longer include “G3.1”; captions still identify the model.

`All viol.` counts pipeline instances `(condition, dataset, repetition, planner pipeline ID)` with at least one confirmed specification violation across evaluated versions or hyperparameter assignments. Each pipeline is counted once. This differs from `Win. viol.`, which checks only the selected winner per run. `Pen. win.` counts the winning violations actually assigned zero in the plotted PA; it is zero for unadjusted curves, even if those curves have independently detected violations.

| Configuration | Confirmed overall violations / all pipeline instances | Unresolved pipeline instances | Violating winners | Penalised winners | Plotted PA (%) |
|---|---:|---:|---:|---:|---:|
| Reference | >= 456/1350 | 824 | 20/45 | 0/45 | 80.39 |
| No CSP | >= 35/45 | 5 | 35/45 | 35/45 | 19.29* |
| No semantic retry | >= 456/1350 | 824 | 20/45 | 20/45 | 49.40* |
| No runtime retry | >= 220/1350 | 995 | 25/35 | 0/35 | 72.41 |
| Poor specification | >= 429/1350 | 834 | 10/44 | 0/44 | 77.16 |
| Specific specification | >= 360/1140 | 655 | 15/45 | 0/45 | 80.04 |

Overall counts are **lower bounds**. Unparseable code, unsupported factories, missing implementations, and parameter/order details that cannot be resolved from retained evidence are not called conforming. A pipeline with no confirmed violation but any unresolved attempted version is marked unresolved; a later conforming winner does not retrospectively resolve every earlier attempt. Hence overall and winning populations must not be conflated.

Non-winning code is not all retained as importable source. The overall calculation uses the retained, originally hash-verified AST-analysis ledger at `age-ml/gpt-analysis/gemini31-compliance-r1-r5/tables/instance_audit.csv` and its concrete structural/parameter findings, checked against each effective specification. Fresh winning-source checks supplement those records. This is not a new execution or a fresh source-level inspection of every non-winner. Recorded order inversions are checked; unavailable order detail stays outside the confirmed lower bound. Source-analysis/checker hashes are verified, stale run identities excluded, and all fresh winners matched by candidate key and code hash.

Reproduction: run `python figures/campaign/summarise_pipeline_specifications.py --age-ml ../age-ml` after the G3.1 winning recheck and before `python tables/update_resources_gov.py`. It writes `figures/campaign/pipeline-specification-checks.json`, including per-pipeline outcomes, coverage, input hashes and six-configuration summaries. Confirmed counts use all recorded fit attempts, including failed fits, not just successful pipelines.

Only No CSP and No semantic retry receive the PA penalty, as previously requested. Their plotted scores are 19.29% and 49.40%; the reference stays at its raw 80.39%. Table 5 now states these exact plotted values and the penalty counts so the different score criteria are visible. Other chart axes and the original per-dataset performance tables are unchanged.
