# Plan: consistent governance metrics (§1, §6.3, §6.4, radars)

Status: **plan only, not implemented** (2 December 2026).
Prerequisite done: the three radars were regenerated from the current
`figures/campaign/generate_radars.py` (age-ml `results/gemini-run1` @ `395b541b`,
MLZero benchmark `results/mlzero-gemini`). They now show 5 axes, G3.1 only for
ablation/specification, and ν = BA as in §6.2. Before this, the PDFs came from the
`fc89785` script (lineage completeness, policy compliance, plan fidelity; G2.5+G3.1
panels; chance-corrected ν).

## 1. Inventory

| Feature | Intro (informal, l. 100–106) | §6.3 (formal) | Current script | Old PDFs |
|---|---|---|---|---|
| Reliability | every job delivers a usable model | % runs with an *eligible* model | same; ablation radar overrides with "eligible after post-hoc spec check" (from `tables/resources-gov1.tex`) | yes |
| Score repeatability | similar scores on reruns | 100·max(0, 1−2σ̄), successful runs, datasets with n≥2 | same | yes |
| Robustness to the LLM | comparable performance with older/smaller LLMs | cross-LLM consistency 100(1−Δ̄), mean ν·n/5 | same | yes |
| Inspectable exploration | alternatives exposed, not only the winner | explored alternatives = successful evaluations per run / 30 | same | yes |
| Policy compliance | listed | **missing** (§ "Policy compliance" commented out, l. 961–1027) | only as a penalty zeroing ν for No CSP and No sem. retry | axis |
| Lineage completeness | — | — | — | % candidates with code, config, split, seed, outcome, model id |
| Plan fidelity | — | commented out | — | 100 − % audited code versions deviating from plan |
| Predictive performance ν | — | §6.2 | raw ν, or spec-adjusted ν for 2 variants | old ν |

## 2. Problems (most severe first)

1. **Selective penalty.** `figures/campaign/winning-specification-checks*.json` checks the
   winners of *all* configurations, but the penalty is applied only to No CSP and No sem.
   retry. Winners with a detected violation:

   | Config | G3.1 | G2.5 |
   |---|---|---|
   | Reference | 20/45 | 13/45 |
   | No CSP | 35/45 | 9/39 |
   | No sem. retry | 20/45 | 17/45 |
   | No run. retry | 25/35 | 10/39 |
   | Poor | 10/44 | 10/44 |
   | Specific | 15/45 | 13/45 |

   Uniformly applied, G3.1 Reference spec-adjusted ν = 0.49 = No sem. retry. The paper
   reports Reference 45/45 eligible, ν = 0.80.
2. **Possible artefact reuse.** In G3.1, 39/45 No-sem.-retry winners have the same code
   hash and score as Reference (G2.5: 10 same code, 28 same score). Possibly the shared
   `-storage` code cache. Must be explained before this variant counts as an ablation.
3. **Reliability overloaded / double counting.** In the ablation a violation lowers
   reliability (eligible winners) *and* zeroes ν. Eligibility (l. 817) includes runtime
   conformity checks for AGE-ML but only budget+score for MLZero.
4. **"Inspectable exploration" ≠ explored alternatives** (breadth, not inspectability);
   normaliser 30 is AGE-ML's own budget (already conceded at l. 1163).
5. **"Robustness to the LLM" overclaims**: two Gemini variants; "older/smaller" generalises.
6. **Overlaps**: consistency multiplies by n/5 (penalises unreliability); repeatability
   and radar ν are conditional on success (No CSP G3.1 repeatability 100).
7. Lineage completeness is high by construction for AGE-ML and not instrumented in MLZero;
   plan fidelity is a code-version diagnostic of the judge, not a governance requirement.
8. Part of the violations is the known flat `max_iter` executor artefact
   (G3.1: Reference 5/20, No run. retry 10/25, No sem. retry 5/20; G2.5: Reference 4/13).

## 3. Plan

### Step 0 — investigate (blocking for No sem. retry)
- [ ] Explain the 39/45 identical G3.1 Reference/No-sem.-retry winners (code cache?
      campaign config?) in age-ml. If reused, rerun or drop the variant for G3.1.
- [ ] Decide the `max_iter` policy: either fix the checker for the known executor artefact
      for **all** configurations, or report with/without it. Never per configuration.

### Step 1 — definitions (§1 intro, §6.3)
One requirement ↔ one metric; ν shown as outcome, not governance metric.
- [ ] **Reliability**: runs returning a model within budget with a finite score; same for
      all systems/configs; no compliance component. Simplify eligibility at l. 817.
- [ ] **Score repeatability**: unchanged; state "over successful runs only".
- [ ] **Cross-LLM consistency**: rename intro item to consistency across LLMs; drop the
      "older/smaller" generalisation (or scope to the two Gemini LLMs).
- [ ] **Explored alternatives**: rename intro item to breadth of recorded exploration;
      inspectability remains an architectural claim (MLflow lineage), not measured.
- [ ] **Policy compliance**: % runs whose selected winner has no violation detected by the
      post-hoc static check; all AGE-ML configs, both LLMs; n/a for MLZero (no spec given;
      the 0/73 fact may stay in text with that caveat). Describe the checker briefly
      (static, never executes code, absence of detected violation ≠ correctness).
- [ ] RQ2 wording (l. 757) aligned with the five metrics.

### Step 2 — script (`figures/campaign/generate_radars.py`)
- [ ] Remove spec-adjusted ν from plotting (`plotted_performance` → `performance`), drop
      asterisks; remove the `eligible_reliability` override in the ablation radar.
- [ ] Add a `compliance` key from the winner checks (all configs, G3.1 and G2.5).
- [ ] Ablation/specification radars: 6 axes (5 metrics + ν). Governance radar: keep
      5 axes (compliance n/a for MLZero), state this in the caption.
- [ ] Regenerate and commit PDFs together with the script and `radar-metrics.json`.

### Step 3 — tables
- [ ] `tables/resources-gov1.tex`: replace "Eligible winners" with "Runs with model" and
      "Compliant winners" for every row; ν unadjusted, no asterisks.
- [ ] `tab:governance`: optionally add a compliance row (AGE-ML values, MLZero n/a).

### Step 4 — text and claims
- [ ] Figure captions (`fig:governance-radar`, `fig:ablation-radar`,
      `fig:specification-radar`) list exactly the plotted axes.
- [ ] Ablation paragraphs (No CSP, No sem. retry) report compliance instead of
      "eligible winners" / "adjusted score".
- [ ] Revise claims to the uniform numbers:
  - runtime retry → reliability (77.8 vs 100, G3.1): supported;
  - CSP → compliance: supported with G3.1 only (35/45 vs 20/45 violations); not with G2.5;
  - semantic retry → no measurable effect on winner compliance (pending Step 0);
  - Reference itself has non-compliant winners: say so, and that the judge is not a
    guarantee (consistent with the commented audit summary).
- [ ] Update abstract (l. 46), RQ3 answer, conclusions (l. 1182–1194), limitations (l. 1163).
- [ ] Remove the `\gcsidenote`s at l. 907–909 and l. 1049.

### Rejected alternative
Keep compliance folded into reliability: only defensible if Reference is checked too,
which drops Reference to 25/45 (G3.1) — worse presentation than a separate axis, and still
double-counts if ν is also adjusted.
