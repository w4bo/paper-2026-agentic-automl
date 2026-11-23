"""Estimated LLM usage of AGE-ML runs: exact call counts times sampled per-call usage.

``ageml-llm-calls.csv`` holds, per dataset run, the number of Gemini API calls
(``generateContent`` requests counted in the campaign execution logs).
Per-call usage is the mean over traced calls sampled from the campaigns' MLflow store
(99 calls for Gemini 2.5 Flash, all on regression datasets; 1,304 for Gemini 3.1 Flash Lite).
Cost uses list prices ($/Mtok), billing cached input at 10%; the same rule prices MLZero.
"""

import csv
from pathlib import Path

PRICES = {"gemini-2.5-flash": (0.30, 2.50), "gemini-3.1-flash-lite": (0.25, 1.50)}  # input, output
PER_CALL = {  # mean input, cached input, output tokens per call
    "gemini-2.5-flash": (7860.4, 6493.4, 1083.8),
    "gemini-3.1-flash-lite": (24109.9, 20802.5, 143.5),
}
CAMPAIGN_MODEL = {
    "gemini25-flash-hamlet-cv-w8-storage": "gemini-2.5-flash",
    "gemini31-flash-lite-hamlet-cv-w8-storage": "gemini-3.1-flash-lite",
}


def cost(model, inp, cached, out):
    p_in, p_out = PRICES[model]
    return ((inp - cached) * p_in + cached * p_in / 10 + out * p_out) / 1e6


def calls():
    """{(campaign, condition, run, dataset): calls}"""
    with open(Path(__file__).parent / "ageml-llm-calls.csv") as f:
        return {(r["campaign"], r["condition"], r["run"], r["dataset"]): int(r["llm_calls"]) for r in csv.DictReader(f)}


def estimate(campaign, n):
    """(tokens, cost) estimated for n calls of the campaign's model."""
    model = CAMPAIGN_MODEL[campaign]
    inp, cached, out = (n * x for x in PER_CALL[model])
    return inp + out, cost(model, inp, cached, out)


if __name__ == "__main__":
    assert abs(cost("gemini-2.5-flash", *PER_CALL["gemini-2.5-flash"]) - 0.0033144) < 1e-6
    assert abs(cost("gemini-3.1-flash-lite", *PER_CALL["gemini-3.1-flash-lite"]) - 0.0015618) < 1e-6
    assert len(calls()) == 540
    print("ok")
