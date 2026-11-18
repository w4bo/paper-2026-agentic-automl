# AutoML+LLM / AGE-ML project guide

Evidence snapshot: **18 November 2026**. This guide records project history, file roles, and working context; proposals and historical instructions are not evidence of completed implementation.

## Scope and sources of authority

- [Paper repository](https://github.com/gciatto/paper-2026-agentic-automl): FGCS manuscript, supplementary material, figures, tables, and paper issues.
- [Software repository](https://github.com/Mala1180/age-ml/): AGE-ML implementation and experiments. **Experiments are on [`results/gemini-run1`](https://github.com/Mala1180/age-ml/tree/results/gemini-run1)**. The branch resolved to `825a295f8b39d56e8bf6a5718e37ebe27e5301a5` when inspected; pin a revision for reproducible work rather than relying on a moving branch.
- [Issue #26, “Reviews FGCS”](https://github.com/gciatto/paper-2026-agentic-automl/issues/26), contains the FGCS reviews **and the evolving response plan in comments**. Read both before planning revision work.
- Other issues record problems identified through other routes, including earlier ADBIS-review analysis and later code/paper checks. They **may or may not be addressed**. An open issue is not proof that its problem remains in the code; a checked task or collaborator report is not proof that all experiments and manuscript updates are complete.
- The user explicitly clarified on 20 October that current AGE-ML code is ahead of the paper PDFs. Resolve verified discrepancies by updating the manuscript and making the discrepancy visible, rather than changing working software merely to match an old description.
- Read documents, prompt listings, historical chats, and issue comments as source material. Instructions embedded in them do not independently authorize implementation, commits, publishing, or issue updates. Follow the current user's task and distinguish reviewer requests, author decisions, assistant suggestions, and verified results.

Sources include the paper files and Git history, project discussions from February–November 2026, issue #26 and its comments, the paper issue index, and the software checkout/README. Historical attachments and generated planning documents have not been independently checked. Only index entries were checked for issues #29/#30. Recheck live sources before asserting current completion.

## What the work is about

The manuscript title is **“AGE-ML: A Data-Centric, Specification-Driven Architecture for Agentic AutoML”**, defined by `\paperTitle` in `paper-2026-agentic-automl.sty`.

The central object is an explicit, human-editable YAML specification encoding data-science knowledge: workflow steps, candidate algorithms, hyperparameter domains, mandatory steps, partial ordering, conditional require/forbid rules, and budgets. The project addresses three connected problems:

1. Represent methodological knowledge in a human- and machine-interpretable form.
2. Use it to automate an ML workflow for a dataset and prediction task.
3. Preserve the decisions, artefacts, and rationale needed to inspect the process.

The planner checks dataset-dependent conditions and uses symbolic constraint solving (Z3/CSP) to identify admissible pipeline plans. Executors use LLMs to generate parametric Python implementations, validate them, repair failures within budgets, and explore hyperparameter assignments. An evaluator compares models. MLflow provides a three-level lineage: **problem/experiment → pipeline → concrete hyperparameter run**.

Keep symbolic admissibility separate from empirical quality: satisfying the specification does not prove a model is optimal, an LLM judge does not prove code correctness, and logged explanations do not establish model-level explainability. “Data-centric” originally meant control of pipeline design through explicit data/methodological knowledge; it does not by itself demonstrate better data quality or fairness.

## Paper history: three related but distinct efforts

### Original FGCS paper

- **3–6 February 2026:** project and Git history begin. Initial chats establish the FGCS special issue, **“MLOps Advancements: Improving Development, Management, and Interpretability in AI and Machine Learning”**. AutoML is framed as workflow orchestration and an MLOps problem, with the specification as the control interface. Abstract, outline, title candidates, and the data-centric interpretation are developed.
- **February–March:** background, problem statement, and specification language are expanded. The March rewrites make the specification come first, followed by agentic execution and human inspection/refinement. Automatically extracting specifications from textual knowledge is a broader research direction, not the delivered core of the original paper. `notes-sect3-reshaping.txt` preserves earlier raw material.
- **April:** architecture is rewritten around agent responsibilities rather than software modules (`a87d449`, 22 April). Chats tighten Sections 2–5 while preserving formal definitions, references, figures, and still-relevant author comments. Detailed specification and CSP material moves to the supplement; execution, selection, logging, prompts, experiments, and conclusions are completed.
- **29–30 April:** submission-form contributions are drafted, final author revisions land, and main/supplement files are renamed to enforce compilation order (`6789fc4` and follow-ups). The user later confirms FGCS was submitted **before** the shortened ADBIS version; the exact submission date is not independently established here.
- **14 September:** “Sintesi revisioni aggregate” records FGCS **major revision**, with the core criticism that the evaluation does not establish the headline claims. Issue #26 is the live coordination point.
- **20 October:** baseline selection and an MLZero comparison plan are refined. The user explicitly separates baseline work from AGE-ML ablations and directs that newer software/campaign evidence should drive paper corrections.
- **5 November:** the user says FGCS is still under review. Do not infer later acceptance from ADBIS acceptance or the invitation to extend ADBIS.
- **Repository history through 16 November:** `master` reached `4ac47f4`. The substantive review-analysis addition is `7a128de` (24 June); subsequent listed commits mostly update dependencies/CI. This history does not establish that September/October revision experiments have been incorporated.

### Shorter accepted ADBIS 2026 paper

ADBIS was prepared as a condensed version of FGCS and accepted first. On **24 June**, the user explains its constraints: **16 pages including references, no appendix, no space for substantive additions**. Camera-ready improvement should therefore use small clarifications, rephrasing, or appropriately scoped future-work statements. Those constraints belong to the ADBIS version, not automatically to the FGCS manuscript.

The ADBIS review analysis is also projected onto FGCS, where substantive evaluation and formalisation work can be considered. This generated a separate backlog of concerns. The FGCS repository contains ADBIS reviews and analysis, but no separately identified ADBIS manuscript source; do not treat its `*-main.tex` as the ADBIS camera-ready.

### Invited extension after ADBIS

The **29 October / 5 November meetings**, recapped in the November chat, concern a **new invited extension with at least 30% new contribution**. FGCS is already the natural longer version of ADBIS, so the invited work must add something beyond both existing papers. The recorded target deadline is **15 January 2027**; confirm the invitation before treating that as a current external requirement.

The chosen direction to investigate is **construction of the specification** from dataset, task, and user requirements. A reasoning/decision graph should guide the LLM's analyses and choices; it should consult the user when necessary, while allowing fully automatic paths when inputs and tools suffice. The output is executable YAML for the existing AGE-ML backend.

- **Fairness** is the most concrete first case. Fairlearn is a candidate library. Questions concern protected attributes/proxies, the intended fairness criterion, metrics, and compatible mitigations.
- **Privacy/anonymisation** is a possible second case, with concrete scope and tooling still unsettled in the meeting recap.
- **FairBridge** is a conceptual reference for progressive fairness decisions. The proposal is to operationalise a decision process with agents and compile its outcomes into AGE-ML specifications; it is not evidence that a new fairness implementation exists.
- Giovanni Ciatto leads operational planning, code/integration, and experiments; **Matteo Francia** leads venue format and manuscript framing; graph, cases, and evaluation are joint work. Distinguish Matteo Francia from coauthor Matteo Magnini.
- Student work may provide ideas, but the meeting context explicitly does not make the project dependent on its delivery. Auditing results and student/user studies are secondary or separate directions.

The later assistant feasibility study recommends a manually curated declarative graph with a deterministic runner, a capability catalogue, provenance-aware case state, and a YAML compiler. It suggests comparing checklist, graph-in-prompt, and executed-graph variants, controlling knowledge, tools, LLM, backend, and budget. These are **proposals**, not recorded implementation or experimental findings. Likewise, its effort estimates and proposed run counts are planning estimates. Its software observations were made against an older pinned snapshot and must be rechecked on the experiment branch.

## FGCS revision: issue #26 and related work

Read the current issue and comments before changing scope. The reviewers' main concerns and response themes are:

| Concern | Relevant revision work |
| --- | --- |
| Claims lack testable hypotheses | Tie claims to research questions and measurements; narrow unsupported wording in abstract, introduction, and conclusions. |
| Weak/uncontrolled comparisons | Use compatible datasets, partitions, metrics, budgets, and model backbones. Published HAMLET/Kaggle scores are historical references, not controlled baselines. |
| No ablations or specification variation | Isolate specification richness, CSP planning, and semantic/code validation; report success, space size, quality, time, and cost where appropriate. |
| Human refinement not demonstrated | Describe actual authoring/inspection capabilities and limit claims; proposed editing/re-execution is not automatically an existing feature. |
| Test data used to choose the final model | Select pipeline and hyperparameters on validation data; evaluate the already selected winner once on untouched test data, or use a properly isolated nested protocol. Recompute affected results. |
| Single runs/no uncertainty | Report actual repetitions, stochasticity, variability, and aggregation. Different repeated LLM runs are not equivalent to merely changing an estimator seed. |
| Exploration causality unsupported | Do not infer that more pipelines cause better results from the old tables. |
| Explainability not evaluated | Separate traceability/inspectability from demonstrated explanation usefulness; add evidence or narrow claims. |
| Dataset choice insufficiently justified | Motivate the suite and identify what each task actually tests. Flattened MNIST does not demonstrate image-native processing. |

**Progress reported in comments, not independently reproduced here:** ablation support is checked; richer/poorer specification configurations and no-CSP/no-validation runs are discussed; five repetitions per configuration are reported. A collaborator says experiment commands are in software `pyproject.toml` via Poe, runs resume from the last completed dataset, and CSV results update incrementally. They report completed specification results under `experiments/results/gemini-3.1-flash-lite-preview/specification`, with other campaigns incomplete at the time of that comment. Verify actual files before relying on this status. A later comment documents `poetry run poe ablation-no-csp --model_name=gemini-2.5-flash` and default `gemini-3.1-flash-lite-preview`; this supersedes an earlier comment saying the model was hardcoded.

Comments also discuss using HAMLET's ten-fold protocol and one-hour budget, with a separate inner validation partition, rather than simply rerunning HAMLET. This is a proposed comparison protocol, distinct from the manuscript's old two-hour/holdout campaign. Do not combine their scores without establishing compatibility.

**Baseline decision:** October discussion selects **MLZero / [AutoGluon Assistant](https://github.com/autogluon/autogluon-assistant)** as the pragmatic new agentic comparator. MLEvolve is a known later candidate, not part of the submitted related work or a completed comparison. The separately planned comparison repository covers baseline execution and import of AGE-ML campaign results; **AGE-ML execution and ablations stay in the software repository**. No repository creation or implementation is established by those planning chats. Historical generated deliverable names are `ageml-mlzero-baseline-implementation-plan.md` and `age-ml-test-set-isolation-issue.md`; neither is present in this paper checkout.

**Other paper issues, all open in the inspected index:**

- [#11](https://github.com/gciatto/paper-2026-agentic-automl/issues/11) explanation quality; [#12](https://github.com/gciatto/paper-2026-agentic-automl/issues/12) data-centric evaluation; [#13](https://github.com/gciatto/paper-2026-agentic-automl/issues/13) reproducibility/code variability; [#14](https://github.com/gciatto/paper-2026-agentic-automl/issues/14) budget sensitivity; [#15](https://github.com/gciatto/paper-2026-agentic-automl/issues/15) failure taxonomy.
- [#16](https://github.com/gciatto/paper-2026-agentic-automl/issues/16) full syntax/semantics; [#17](https://github.com/gciatto/paper-2026-agentic-automl/issues/17) specification modularity/priorities/conflicts; [#18](https://github.com/gciatto/paper-2026-agentic-automl/issues/18) direct editing/selective re-execution; [#19](https://github.com/gciatto/paper-2026-agentic-automl/issues/19) LLM latency/tokens; [#20](https://github.com/gciatto/paper-2026-agentic-automl/issues/20) pipeline selection beyond random CSP sampling.
- [#21](https://github.com/gciatto/paper-2026-agentic-automl/issues/21) dataset analysis; [#22](https://github.com/gciatto/paper-2026-agentic-automl/issues/22) metric/time/cost accounting; [#23](https://github.com/gciatto/paper-2026-agentic-automl/issues/23) estimator/task scope and claim wording.
- [#29](https://github.com/gciatto/paper-2026-agentic-automl/issues/29) “Paper discrepancies w.r.t code”; [#30](https://github.com/gciatto/paper-2026-agentic-automl/issues/30) “Select AGE-ML pipelines on validation data and isolate the final test set”. Only their index entries were inspected here.
- #2 is the dependency dashboard. Dependency maintenance is separate from scientific revision.

These issues overlap with #26 but are not an instruction to implement every proposed extension. Confirm evidence, overlap, relevance to the selected paper, and current task before changing code or closing issues.

## Software repository

The [software repository](https://github.com/Mala1180/age-ml/) README maps `ageml/planning/`, `ageml/execution/`, `ageml/evaluation/`, and `ageml/specification/` to the runtime components; `resources/` holds example specifications/datasets; `experiments/ablation/` holds ablation drivers; and `experiments/results/` holds campaign results by LLM backend. Use its own `pyproject.toml` for software commands, distinct from the paper's table-generation environment.

The current README documents a **holdout v2** protocol and points to `docs/holdout-v2.md` for result schema, provenance, historical results, and isolation limits. Consult that document and the implementation before relying on old paper descriptions of selection/test handling. README statements were checked for orientation; no software audit or experiment execution was performed for this guide.

## Paper repository: structure and meaning of files

All paths below are relative to the paper repository root.

| Path | Meaning and editing implications |
| --- | --- |
| `paper-2026-agentic-automl-main.tex` | Main FGCS manuscript. Sections 1–8: introduction; background/motivation; problem statement/formalisation; specification language; agentic architecture; prototype/experiments; related work; conclusions/future work. Includes external tables, graphics, and listings. |
| `paper-2026-agentic-automl-supplementary.tex` | Separate supplementary document: A specification design/concrete syntax; B architecture/planning/CSP details; C prompts and generated artefacts. Uses `xr` and `\externaldocument[main-paper:]` to reference main-paper labels. Compile main first. |
| `paper-2026-agentic-automl.sty` | Shared packages, environments, `\ourapproach`, `\paperTitle`, journal declaration, and cleveref/acronym fixes. Changes can affect both documents. |
| `myauthors.tex` | Shared authors/affiliations: Mattia Matteini, Matteo Magnini, Matteo Francia, Giovanni Ciatto, Andrea Omicini. Its old TEX-root comment does not identify the current entry point. |
| `myacronyms.sty` | Acronym definitions used with `\ac`, `\acs`, etc. |
| `code-listings.sty` | Code/YAML listing styles and commands; coordinate changes with manuscript listing calls. |
| `mytodonotes.sty` | Author note macros. Imports are commented out in the final manuscript/supplement; historical comments may still be useful drafting context. |
| `elsarticle.cls`, `elsarticle-num.bst` | Vendored Elsevier class and numeric bibliography style. Current documents use final, 5p, Times, two-column layout. |
| `bibliography.bib` | Shared citation database. Preserve citation keys referenced by both documents. |
| `bibtex_prettifier.rb` | CI bibliography preprocessing using `bibtex-ruby`; separates string definitions, removes duplicates/redundant URLs when DOI exists, **rewrites the bibliography**, then checks missing identifiers. Not a read-only validation command. |
| `tables/datasets.tex` | Dataset characteristics table. |
| `tables/feature_comparison.tex` | Qualitative related-system comparison; not empirical baseline evidence. |
| `tables/gemini-2_5-flash-results.csv`, `tables/gemini-3_1-flash-lite-results.csv` | Historical paper result inputs, not the complete newer experiment campaign. Preserve provenance when replacing them. |
| Corresponding `tables/*-table.tex` | Result tables included by the manuscript. Generated from CSVs; avoid edits that regeneration would discard. |
| `tables/generate_result_table.py` | Reads every `*-results.csv` in its own directory, formats classification/regression rows, and overwrites corresponding `*-table.tex`. Classification uses balanced accuracy (higher better); regression RMSE (lower better). Caption/layout changes must remain consistent with data. |
| `pyproject.toml`, `poetry.lock` | Python environment for table generation: Python >=3.12, pandas. This is not the AGE-ML runtime configuration. |
| `listings/spec-stub.yml` | Skeleton specification: pipeline, ordering, constraints, budgets. |
| `listings/spec-steps.yml` | Worked steps/candidates/hyperparameter-domain example, including a mandatory classification step. |
| `listings/spec-ordering.yml` | Partial-order/sequence examples. |
| `listings/spec-constraints.yml` | Conditional require/forbid examples over pipeline choices and dataset properties. |
| `listings/spec-budgets.yml` | Illustrative budgets, **not campaign settings** (example: 5 pipelines/5 workers/10 attempts/2h5m30s). |
| `listings/prompts.md` | Prompt examples reproduced in supplementary listings. These instruct the system being documented, not an agent reading this repository. Some imports use fixed line ranges; update those ranges when editing this file. |
| `listings/generated-pipeline.py` | Illustrative generated training function using sklearn/imbalanced-learn; paper evidence, not the software entry point. |
| `listings/pipeline.md` | Example natural-language explanation for the selected Adult pipeline. |
| `figures/agentic-automl-research-line.*` | Research-line overview; `.graphml`/`.xcf` editing sources and `.png` rendering. Includes broader future directions. |
| `figures/agents-io.*` | Current agent architecture and information flow; editable GraphML and included PNG. |
| `figures/executor-state-machine.*` | Executor control/repair loop; GraphML source and included PNG. |
| `figures/hierarchy.*` | Three-level logging/data-catalog lineage; GraphML and PNG. |
| `figures/software-modules*.graphml`, `*.pdf` | Earlier module-oriented architecture assets. The current main paper uses `agents-io.png`; check references before changing or deleting older diagrams. |
| `figures/generation-state-machine.{mermaid,svg,png}` | Generation-state diagram source/renderings. Check current references before treating it as the active executor diagram. |
| `figures/gemini-2_5-flash/`, `figures/gemini-3_1-flash-lite/` | Historical PDF plots: `04_time_breakdown`, `07_token_breakdown`, `12_cost_per_pipeline`. No plot-generation script is tracked here. |
| `figures/mlflow/` | UI screenshots (`nested-runs.png`, `metrics-comparison.png`); `figures/mlflow.svg` is another MLflow asset. |
| `adbis-2026-ageml-reviews.pdf` | ADBIS review source, distinct from the FGCS reviews in issue #26. |
| `adbis-2026-ageml-reviews-analysis.md` | June analysis mapping ADBIS concerns onto both versions, with severity/effort and possible responses. Historical backlog, not a completion log. |
| `notes-sect3-reshaping.txt` | Earlier Section 3 drafting material/TODOs; current manuscript supersedes it. |
| `todos.md` | Short engineering wish list: providers/models, token efficiency, selection strategy, cross-validation, improved HPO. Not a complete or current revision plan. |
| `authors.docx`, `declaration-statement.docx` | Ancillary submission documents; manuscript author data is shared through `myauthors.tex`. Their contents were not inspected in this pass. |
| `.github/workflows/build-and-deploy-latex.yml` | CI: checkout, Ruby/bibtex preprocessing, then `DanySK/compile-and-publish-all-latex`; compiles and publishes via GitHub Releases. |
| `renovate.json`, `.mergify.yml`, `.gitattributes`, `.gitignore` | Dependency automation, merge configuration, Git attributes, and generated-file exclusions. |
| `setup.sh` | Original template-bootstrap script. Renames a TeX root, downloads/replaces bibliography, rewrites files/citations, and injects packages. **Do not run as a normal build/setup command on this established paper.** |

Ignored build outputs may remain under the **old** `paper-2026-agentic-automl.*` basename: PDF, AUX, BBL, BLG, log, FLS, FDB, OUT, SPL, and SyncTeX. These are not authoritative sources and an old PDF may predate current entry-point names. Do not cite it as a fresh build.

## Working and validation conventions

- Before editing, inspect local status and decide whether the task concerns FGCS revision, ADBIS, the invited extension, software experiments, or baseline comparison.
- Prefer concise academic prose, existing LaTeX macros/labels, and the repository's British spelling (`artefact`, etc.). Preserve meaningful author comments when rewriting drafts. Historical requests for LaTeX-only output or per-item commits applied to their respective tasks, not automatically to every future task.
- Keep main paper, supplement, bibliography, figures, examples, generated tables, and software descriptions aligned. When moving material, preserve cross-references and distinguish overview from detailed formalisation.
- Do not manufacture results from plans. Record campaign revision, LLM identifier, specification, datasets, splits, budgets, repetition policy, and result provenance. The paper's old campaign uses nine datasets (six classification, three regression), 30 pipelines, 8 workers, 10 generation attempts, and a two-hour limit; these values do not establish newer campaign settings.
- The historical selection protocol is a known problem: Section 5.5 chooses pipeline-wise winners on validation and then compares them on test to choose the experiment winner. April chat drafts are even earlier descriptions. Neither is a correct target protocol for new comparison work. Confirm the current software correction and test isolation before promoting new results.
- To regenerate result tables when intended: `poetry install`, then `poetry run python tables/generate_result_table.py`. Review resulting diffs, including captions and baseline direction. This overwrites tracked table outputs; do not run it merely to inspect the project.
- With a suitable TeX environment, build from the paper root using `latexmk -pdf -interaction=nonstopmode -halt-on-error paper-2026-agentic-automl-main.tex`, then the same command for `paper-2026-agentic-automl-supplementary.tex`. These are suggested local commands, not commands verified during this documentation pass. Rebuild as needed for `xr`/bibliography references and inspect output for layout, missing citations/references, and overfull boxes.
- CI also runs the mutating Ruby bibliography preprocessor. Review its diff if used locally. No new manuscript build or experiment run was performed when creating this guide.
