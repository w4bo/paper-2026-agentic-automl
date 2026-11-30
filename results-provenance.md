# Numbers and extraction process (FGCS revision)

This note records where the experimental numbers in the paper come from and how they were computed.
State as of 2026-11-27, against the working tree of this repository (branch `feat-review`, on top of `1bf1bfc`, with uncommitted changes).

## 1. Sources

| Source | Repository / revision | What is read |
|---|---|---|
| AGE-ML runs | `age-ml`, branch `results/gemini-run1`, `395b541b` | `experiments/results/<campaign>/<condition>/run-<r>/ageml-evaluation-v3/results.csv` (column `Search CV Score (selection; not independent test)`), `protocol/**/validation_candidates.csv` |
| MLZero runs | `experiments-ageml-mlzero-benchmark`, branch `results/mlzero-gemini`, `6aca40e7` | `artifacts/campaigns/<campaign>/report/paired_cv_scores.csv`, `report/mlzero_runs.csv`, `runs/**/record.json`, `runs/**/mlzero/node_*/states/*` |
| Published AutoML | HAMLET, Auto-sklearn, H2O from FranciaGP23 | `tables/campaign-hamlet.tex` (single run per dataset, HAMLET's best knowledge setting) |
| Datasets | benchmark repo, `artifacts/datasets-cv/<dataset>/*/data.csv.gz` | targets for RMSE_0 |

Campaigns:

- AGE-ML: `gemini25-flash-hamlet-cv-w8-storage` (G2.5), `gemini31-flash-lite-hamlet-cv-w8-storage` (G3.1); conditions `baseline` (reference), `no-csp`, `validation-no-semantic-retry`, `validation-no-execution-retry`, `specification-poor`, `specification-specific`.
- MLZero: `mlzero-gemini-25-flash-hamlet-cv-s42-1h-local-factory-v5` (G2.5), `mlzero-gemini-31-flash-lite-hamlet-cv-s42-1h-local-factory-v5` (G3.1), upstream commit `f228cd7`.
- Common protocol: 9 datasets (6 classification: wilt, texture, madelon, har, adult, mnist_784; 3 regression: california_housing, ames_housing, auto_mpg), 5 repetitions, the same 10 unshuffled folds (stratified for classification), seed 42, temperature 0, one-hour budget, 16 CPUs / 50 GiB.

## 2. Predictive performance (Tables 2 and 3)

Files: `tables/performance-g31.tex` (label `tab:performance-summary`), `tables/performance-llm.tex` (`tab:performance-llm`).
The original all-systems table `tables/performance-summary.tex` is kept but commented out in the main file.

### 2.1 Per-run score

- Score of a run = 10-fold cross-validated score of the selected model (AGE-ML: `results.csv`; MLZero: `cv_score` in `paired_cv_scores.csv` for runs with `status == completed`).
- Classification: balanced accuracy (BA).
- Regression: nRMSE = RMSE / RMSE_0, where RMSE_0 is the 10-fold RMSE of predicting the training-fold mean (same folds; `rmse_of_mean_predictor()` in `figures/campaign/generate_radars.py`):

| Dataset | RMSE_0 |
|---|---|
| Ames Housing | 79020.252 |
| California Housing | 116172.848 |
| Auto MPG | 7.945 |

  Standard deviations are divided by the same RMSE_0.

### 2.2 Aggregation and formatting

- Cell = mean +- sample standard deviation over the repetitions that produced an eligible model; their number in parentheses when lower than 5. Rounded to two decimals.
- Grey: means over fewer than 3 of 5 runs (MLZero G3.1: MNIST_784, 2 runs; California Housing, 1 run). Grey values are not eligible for bold.
- Bold: eligible values within 0.01 of the best per dataset (Table 3: within the same LLM).
- Averages (rows added in the working tree): datasets weighted equally, using successful-run means (grey values included); "Average overall" uses nu = BA for classification and max(0, 1 - nRMSE) for regression. Published systems are averaged over their five classification datasets.

### 2.3 Values (G3.1; Table 2)

| Dataset | Metric | HAMLET | Auto-sklearn | H2O | MLZero G3.1 | AGE-ML G3.1 |
|---|---|---|---|---|---|---|
| Wilt | BA | 0.98 | 0.97 | 0.95 | 0.96 +- 0.01 | 0.97 +- 0.00 |
| Texture | BA | 1.00 | 1.00 | 1.00 | 1.00 +- 0.00 | 1.00 +- 0.00 |
| Madelon | BA | 0.88 | 0.84 | 0.85 | 0.80 +- 0.05 | 0.88 +- 0.00 |
| HAR | BA | 0.96 | 0.96 | 0.96 | 0.96 +- 0.00 | 0.96 +- 0.00 |
| Adult | BA | 0.81 | 0.84 | 0.83 | 0.85 +- 0.00 | 0.82 +- 0.00 |
| MNIST_784 | BA | -- | -- | -- | 0.98 +- 0.00 (2) | 0.97 +- 0.00 |
| California Housing | nRMSE | -- | -- | -- | 0.49 (1) | 0.60 +- 0.00 |
| Ames Housing | nRMSE | -- | -- | -- | 0.32 +- 0.00 | 0.43 +- 0.00 |
| Auto MPG | nRMSE | -- | -- | -- | 0.32 +- 0.00 | 0.33 +- 0.00 |
| Runs with a model | | n.r. | n.r. | n.r. | 38/45 | 45/45 |

### 2.4 Values per LLM (Table 3)

| Dataset | MLZero G2.5 | AGE-ML G2.5 | MLZero G3.1 | AGE-ML G3.1 |
|---|---|---|---|---|
| Wilt | 0.94 +- 0.03 | 0.97 +- 0.00 | 0.96 +- 0.01 | 0.97 +- 0.00 |
| Texture | 1.00 +- 0.00 (4) | 1.00 +- 0.00 | 1.00 +- 0.00 | 1.00 +- 0.00 |
| Madelon | 0.82 +- 0.05 (4) | 0.88 +- 0.00 | 0.80 +- 0.05 | 0.88 +- 0.00 |
| HAR | 0.57 +- 0.46 (4) | 0.96 +- 0.00 | 0.96 +- 0.00 | 0.96 +- 0.00 |
| Adult | 0.80 +- 0.03 (3) | 0.82 +- 0.00 | 0.85 +- 0.00 | 0.82 +- 0.00 |
| MNIST_784 | 0.39 +- 0.51 (3) | 0.97 +- 0.00 | 0.98 +- 0.00 (2) | 0.97 +- 0.00 |
| California Housing (nRMSE) | 0.52 +- 0.03 | 0.61 +- 0.01 | 0.49 (1) | 0.60 +- 0.00 |
| Ames Housing (nRMSE) | 0.34 +- 0.02 (3) | 0.42 +- 0.04 | 0.32 +- 0.00 | 0.43 +- 0.00 |
| Auto MPG (nRMSE) | 0.33 +- 0.01 (4) | 0.33 +- 0.00 | 0.32 +- 0.00 | 0.33 +- 0.00 |
| Runs with a model | 35/45 | 45/45 | 38/45 | 45/45 |
| Average classification (BA) | 0.75 | 0.93 | 0.93 | 0.93 |
| Average regression (nRMSE) | 0.40 | 0.45 | 0.38 | 0.45 |
| Average overall (nu) | 0.70 | 0.80 | 0.83 | 0.80 |

Unrounded nRMSE means (before -> after dividing RMSE by RMSE_0):

| | MLZero G2.5 | MLZero G3.1 | AGE-ML G2.5 | AGE-ML G3.1 |
|---|---|---|---|---|
| California (RMSE) | 60168 +- 4011 -> 0.5179 +- 0.0345 | 56493 (1) -> 0.4863 | 70644 +- 799 -> 0.6081 +- 0.0069 | 70224 +- 0 -> 0.6045 |
| Ames (RMSE) | 26744 +- 1874 -> 0.3384 +- 0.0237 | 24938 +- 10 -> 0.3156 +- 0.0001 | 33041 +- 2769 -> 0.4181 +- 0.0350 | 33820 +- 0 -> 0.4280 |
| Auto MPG (RMSE) | 2.657 +- 0.082 -> 0.3344 +- 0.0103 | 2.582 +- 0.037 -> 0.3250 +- 0.0047 | 2.615 +- 0 -> 0.3291 | 2.615 +- 0 -> 0.3291 |

### 2.5 Wins/ties/losses (currently commented out in both tables)

- Against AGE-ML with the same LLM; values rounded to two decimals; a difference counts only if it exceeds both 0.01 and the larger of the two standard deviations; grey values and missing models count as losses. Published systems: over their five datasets.
- Table 2: HAMLET 0/5/0, Auto-sklearn 1/3/1, H2O 0/3/2, MLZero G3.1 2/4/3 (2/4/1 if grey values were excluded instead of counted as losses).
- Table 3, MLZero vs AGE-ML: G2.5 2/5/2, G3.1 2/4/3.

### 2.6 Auto MPG check

Per-repetition RMSE (from `mlzero_runs.csv`):

- MLZero G3.1: 2.551, 2.570, 2.570, 2.574, 2.647 (mean 2.582, sd 0.037).
- AGE-ML: 2.615 in all ten runs.
- MLZero G2.5: 2.583, 2.624, 2.647, 2.773 (repetition 5 produced no model).

Welch t-test MLZero G3.1 vs AGE-ML: t ~ 2.0, df = 4, p ~ 0.12, i.e. no significant difference.

## 3. Operational governance (Table 4 and radar charts)

Script: `figures/campaign/generate_radars.py` (run `check_winning_specifications.py` first; see its docstring).

```
python figures/campaign/check_winning_specifications.py --age-ml ../age-ml
python figures/campaign/generate_radars.py --age-ml ../age-ml --mlzero ../experiments-ageml-mlzero-benchmark
```

The script writes `governance-radar.pdf`, `ablation-radar.pdf`, `specification-radar.pdf`, and `radar-metrics.json` in `figures/campaign/`; a full run takes about 2 minutes.

### 3.1 Definitions (all in [0, 100])

- nu (score of a run): BA for classification, 1 - nRMSE for regression, clipped at 0; runs without a model count as 0.
- Reliability: share of the 45 runs that produce a model. Runs exceeding the overall budget are stopped by the orchestrator (AGE-ML) or the harness (MLZero), so they have no model.
- Repeatability: 100 (1 - 2 mean_d sd_d), with sd_d the population standard deviation of nu over the successful runs of dataset d, over datasets with at least two successful runs.
- Cross-LLM consistency: 100 (1 - mean_d |mean nu_d(G2.5) - mean nu_d(G3.1)|); one value per system.
- Explored alternatives: 100 min(1, n / 30), with n the mean number of successfully evaluated pipelines (AGE-ML) or solutions (MLZero) per run; 30 is a shared normalisation reference.
- Predictive performance: mean over datasets of the mean nu of their successful runs (each dataset counts once).
- Judge- and specification-adjusted performance (ablation and specification charts only, G3.1): see the docstring of `generate_radars.py` and `winning-specification-checks.json`.

### 3.2 Values (`radar-metrics.json`)

| Metric | MLZero G2.5 | AGE-ML G2.5 | MLZero G3.1 | AGE-ML G3.1 |
|---|---|---|---|---|
| Reliability | 77.78 | 100.00 | 84.44 | 100.00 |
| Repeatability | 78.49 | 99.06 | 98.54 | 99.96 |
| Cross-LLM consistency | 75.45 | 99.81 | 75.45 | 99.81 |
| Explored alternatives | 6.59 | 74.15 | 13.48 | 71.93 |
| (evaluated alternatives per run) | (1.98) | (22.24) | (4.04) | (21.58) |
| Predictive performance | 70.34 | 80.43 | 82.53 | 80.39 |

AGE-ML configurations (G2.5 / G3.1):

| Configuration | Reliability | Repeatability | Consistency | Alternatives | Performance |
|---|---|---|---|---|---|
| Reference | 100.00 / 100.00 | 99.06 / 99.96 | 99.81 | 74.15 / 71.93 | 80.43 / 80.39 |
| No CSP | 86.67 / 100.00 | 99.42 / 100.00 | 83.67 | 2.89 / 3.33 | 71.03 / 74.84 |
| No semantic retry | 100.00 / 100.00 | 99.89 / 99.86 | 99.42 | 83.04 / 74.59 | 80.93 / 80.37 |
| No runtime retry | 86.67 / 77.78 | 99.12 / 100.00 | 80.18 | 17.19 / 7.41 | 77.88 / 72.41 |
| Poor specification | 97.78 / 97.78 | 94.68 / 94.30 | 98.23 | 64.89 / 67.70 | 78.31 / 77.16 |
| Specific specification | 100.00 / 100.00 | 99.57 / 99.73 | 99.67 | 68.67 / 74.37 | 80.05 / 80.04 |

G3.1 specification-adjusted performance (plotted for No CSP and No semantic retry only): reference 49.42, No CSP 19.29, No semantic retry 49.40, No runtime retry 21.58, poor 63.68, specific 59.59. Selected winners with a confirmed specification violation (of 45): reference 20, No CSP 35, No semantic retry 20, No runtime retry 25 (of 35), poor 10, specific 15.

### 3.3 Earlier variants (superseded)

- nu was first chance-corrected for classification, (BA - 1/k)/(1 - 1/k), and predictive performance pooled over runs: MLZero G2.5 / G3.1 = 64.94 / 79.35, AGE-ML 76.61 / 76.59.
- Per-dataset averaging with chance correction: MLZero 63.79 / 78.11, AGE-ML unchanged.
- Explored alternatives was 100 log(1+n)/log(101): MLZero 23.64 / 35.06, AGE-ML 97.60 / 97.72.

## 4. MLZero time budget

### 4.1 Where the budget is set

- `configs/gemini{25,31}-hamlet-cv-local-factory-v5.yml`: `budget.search_wall_seconds: 3600` (grace 30 s), `mlzero.hard_timeout_seconds: 3600`, `continuous_improvement: true`, `max_iterations: 10000`.
- `ageml_mlzero_benchmark/hamlet_cv.py:472`: `AGEML_CV_DEADLINE = start + 3600`.
- `ageml_mlzero_benchmark/mlzero.py:318`: the container runs under `timeout --signal=TERM --kill-after=30s 3600s`.
- `ageml_mlzero_benchmark/cv_gate.py:110`: fixed prompt instruction "bound each fit so ALL ten fits finish inside the remaining shared deadline; do not assume 360 seconds per fold".
- `cv_gate.py:161`: last line of every Python/Bash coder prompt, "Remaining TOTAL search time, including all ten fits and overhead: N seconds" (N computed from the deadline; e.g. 3575-3576 s for node 0).
- `cv_gate.py:223-248`: the trusted 10-fold evaluation runs with `timeout=remaining`; results after the deadline are rejected.
- MLZero's built-in AutoGluon guidance adds "try to use presets="extreme"" to the prompt (not found in the benchmark repository).

### 4.2 Static budget audit

Implemented in `mlzero_budget_violations()` / `_fit_time_limits()` of `generate_radars.py` (reporting only, no effect on the metrics).
For every generated program (`node_*/states/python_code.py`), the AST is parsed and every `.fit(...)` call on a `*Predictor` object is inspected:

- unbounded: no `time_limit` argument, or `time_limit=None`;
- over budget: the limit, resolved from module-level assignments and default arguments, times 10 exceeds the remaining seconds stated in that attempt's prompt;
- limits that cannot be resolved statically are taken as compliant (lower bound).

| | G2.5 | G3.1 |
|---|---|---|
| Generated programs | 335 | 245 (186 with an AutoGluon fit) |
| Unbounded / over-budget programs | 1 / 1 | 19 / 2 |
| Runs with at least one such program | 2 | 15 |
| Runs whose selected program is unbounded | 0 | 4 (HAR rep 3, Adult rep 2, Ames reps 2 and 3) |
| Runs without a model because the only program trained until the deadline | 0 | 4 (California reps 1, 2, 3, 5) |

Decision adopted in the paper: only runs that exceed the overall budget are invalid (they are stopped and have no model); unbounded programs that finish in time are valid, since AGE-ML's generated code does not handle time either.

### 4.3 California Housing, MLZero G3.1

Reps 1, 2, 3, 5: node 0 generates an AutoGluon wrapper with `presets='extreme'` and `time_limit=None` (or none), marked SUCCESS after ~30 s with validation score `None`; the trusted 10-fold evaluation then trains until the deadline (~55,600 CPU-seconds, 21 GB peak RSS), `status = no_artifact`, `termination_reason = timeout`.
Rep 4: same preset with `time_limit=300`, which fits in the hour (RMSE 56,493, nRMSE 0.49).
G2.5 always passes a per-fold limit, and all five California runs produce a model.

## 5. Prompts

A side-by-side copy is in the chat deliverable `prompts-ageml-vs-mlzero.md`.

- AGE-ML: the specification (`campaigns/gemini-w8-storage-spec.yml`, `time_budget_seconds: 3600` in the campaign file) goes to the Z3 planner and the orchestrator; the code generator (`ageml/execution/agent.py`) receives a system prompt, dataset info, target, one plan, and the specification's technical details, plus the `build_model` instruction; the judge asks whether the code complies with the plan. No prompt mentions time.
- MLZero: one 35 kB coder prompt per attempt, ~30 kB of which are retrieved AutoGluon tutorials, with the task, the 10-fold factory contract, the budget instruction, and the remaining seconds at the end.

## 6. Points to double-check in the current working tree

- Table 3, G2.5 "Average regression": AGE-ML's 0.45 is bold although MLZero's 0.40 is lower (nRMSE, lower is better).
- Table 2, "Runs with an eligible model": published systems show 45/45, but they report a single run per dataset (previously "n.r.").
