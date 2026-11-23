# Token and cost accounting: open issue (untracked notes, 2026-11-23)

**Status (2026-11-23, later): resolved in the paper.** The cause was found to be trace-ID collisions (see `analysis/token-accounting/README.md` on branch `analysis/token-accounting`, worktree `paper-2026-agentic-automl-tokens`). Section 3 below is superseded by it.
The paper now reports exact LLM call counts (`tables/ageml-llm-calls.csv`) times sampled per-call usage (`tables/llm_usage.py`). Both table generators use them, and all claims in §6, the limitations and the conclusions were rewritten. The bug is deliberately not mentioned in the paper.

These notes affect AGE-ML's tokens/cost in §6.2–6.4 (tables `campaign-effectiveness`, `campaign-resources`, `mlzero-comparison`; RQ0, RQ4, RQ5 text).
They are to be handled in a separate conversation.
Scratch scripts are in the session scratchpad: `cache_check.py`, `dup_check.py`, `agg2.py`, `agg3.py`, `agg4.py`. They were run on `~/Work/Code/age-ml/mlflow.db`.

## 1. How AGE-ML records tokens and cost

- `ageml/common/client.py::get_session_total_token_usage(session)` sums `trace.info.token_usage` and `trace.info.cost` over all MLflow traces tagged with the session.
- The sums go to `results.csv`: `Input Tokens`, `Output Tokens`, `Total Tokens`, `Putative Cost ($)`.
- MLflow 3.18 (poetry.lock) computes these values. Both `mlflow.langchain.autolog()` and `mlflow.gemini.autolog()` are enabled (`enable_mlflow_llm_autologging`).

## 2. Caching: verified, and MLflow accounts for it

Over 4,272 LLM spans in the local `mlflow.db`, the span cost fits this formula exactly (max residual 0):
`input_cost = (input - cache_read) * list_in + cache_read * 0.1 * list_in`, and `output_cost = output * list_out`.

| model | list in | cached in | out ($/Mtok) | share of input tokens cached |
|---|---|---|---|---|
| gemini-2.5-flash | 0.30 | 0.03 | 2.50 | 82.5% (361 spans) |
| gemini-3.1-flash-lite | 0.25 | 0.025 | 1.50 | 86.4% (3911 spans) |

- **MLZero** (benchmark `paired_cv_scores.csv`, `usage` column) reads 8.5% of its input from cache with Gemini 2.5 (0.021M of 0.246M per run) and less than 1% with 3.1 (0.001M of 0.145M).
  - MLZero records no cost. `configs/pricing.yml` has no gemini-2.5-flash entry.
- **Conclusion:** "AGE-ML's repeated, structured prompts share long prefixes that the provider's implicit caching bills at 10%" is supported.
  - Note that it is MLZero, not MLflow, that gets little caching: MLflow prices cached tokens correctly.
- **Reasoning tokens:** LangChain `usage_metadata.output_tokens` includes reasoning (e.g. 4477 output with 4123 reasoning). AGE-ML output therefore includes thinking, as MLZero's `output_tokens` does.

## 3. Problem: MLflow trace-level totals are inconsistent (likely an undercount)

Each Gemini call appears as 2–3 nested LLM spans: `ChatGoogleGenerativeAI` (CHAT_MODEL) > `Models.generate_content` > `Models._generate_content`. Each span carries tokenUsage and cost.

From the 284 traces in the local `mlflow.db`:
- The trace-level `trace_info.input_tokens` equals the **last** top-level LLM call of the trace in 234 of 284 traces. It equals the sum of top-level calls in only 185 (mostly single-call traces). Of the traces, 110 contain more than one top-level call.
- Totals: `trace_info` sums to 14.1M input tokens. Top-level LLM spans (no LLM ancestor) sum to 34.5M. `ChatGoogleGenerativeAI` spans alone sum to 30.8M.
- The ratio `trace_info / sum(top-level spans)`:
  - 0.50 on average for `LangGraph` traces (12 of 48 equal);
  - 0.82 for `RunnableLambda` traces;
  - 0.82 for standalone `Models.generate_content` traces.
- Of 178 calls in standalone `Models.generate_content` traces, 49 have identical (input, output) counts in another trace. These are possibly the same call traced twice (cross-trace double counting).
- **Net:** results.csv probably **undercounts** AGE-ML's tokens and cost, by an unknown factor (in this sample, recorded is about 40% of the span-level sum). There is some double counting in the opposite direction.
- **Caveat:** the local `mlflow.db` has only 284 traces, possibly not from the campaigns. The campaigns' traces live in the container's MLflow store.
- Also, inferring per-run cache share from results.csv (cost − output × price) gives values outside [0, 1]. This confirms that recorded tokens and cost are mutually inconsistent at run level.

## 4. What to do

1. Get the campaign MLflow store (traces) from the container.
2. Recompute per run: the sum over top-level LLM spans (no LLM ancestor in the same trace), deduplicating calls traced twice across traces (match on span timing and token counts). Also recompute cached tokens.
3. Recompute cost with one dated price list for both systems: `uncached * in + cached * 0.1 * in + output * out`. Gemini 2.5 Flash: 0.30 / 0.03 / 2.50. Gemini 3.1 Flash Lite: 0.25 / 0.025 / 1.50.
   - MLZero cost uses the same formula from its `usage` column.
4. Regenerate the `campaign-*` and `mlzero-comparison` tables. Recheck these claims:
   - §6.2: "0.58M tokens and $0.14 (2.5) vs 1.74M and $0.26 (3.1)";
   - §6.3: "cost ×11–12 for CSP", "semantic retry −54%/−39% cost", "specific specification halves tokens";
   - §6.4.2: MLZero uses fewer tokens with 3.1; AGE-ML is cheaper with 2.5;
   - RQ5: "three times the tokens and twice the cost".
5. Consider fixing `get_session_total_token_usage` upstream: aggregate from spans, not `trace.info`. Possibly also disable one of the two autologgers.

## 5. MLZero numbers currently used in the paper (from `paired_cv_scores.csv`, per run mean)

| | in (M) | cached (M) | out (M) | reasoning (M) | calls |
|---|---|---|---|---|---|
| MLZero 2.5 | 0.246 | 0.021 | 0.176 | 0.155 | 52.9 |
| MLZero 3.1 | 0.145 | 0.001 | 0.007 | — | 38.8 |

Estimated MLZero cost with the formula above: about $0.51 per run (2.5) and about $0.04 per run (3.1).
