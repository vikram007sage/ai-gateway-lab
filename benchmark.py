"""Paired workload replay. All traffic, prices and speeds are assumptions."""
import json
from collections import Counter
from pathlib import Path
from random import Random
from statistics import mean

from gateway import CATALOG, Gateway, Query, Rejected

ROOT = Path(__file__).parent


def workload(size, complex_share, seed=42):
    rng = Random(seed)
    for i in range(size):
        complex_task = rng.random() < complex_share
        task = rng.choice(["compare", "analyze"] if complex_task else ["lookup", "summarize"])
        role = rng.choice(["visitor", "support", "finance"])
        doc = rng.choice(["returns", "delivery", "cases", "payout"])
        # Deliberately include unauthorized and over-budget requests.
        question = rng.choice(["Summarize the terms.", "What applies to user@example.org?",
                               "Where can I reach +1 202 555 0135?"])
        if rng.random() < 0.1:
            question += " Order is delayed." * 50
        yield role, Query(question, (doc,), task, rng.choice([48, 80, 128]),
                          deadline_ms=rng.choice([2000, 4000, 5000]),
                          budget_usd=rng.choice(["0.001", "0.005", "0.01"]))


def replay(share, size=1000):
    gateway = Gateway(CATALOG)
    paired = []
    decisions = [Counter(), Counter()]
    masks = 0
    for role, query in workload(size, share):
        pair = []
        for i, standard in enumerate([True, False]):
            try:
                prompt, audit = gateway.prepare(role, query, standard_only=standard)
            except Rejected as exc:
                decisions[i][str(exc)] += 1
                continue
            if "@" in prompt or "202 555" in prompt:
                raise AssertionError("Unmasked fixture")
            decisions[i][audit["tier"]] += 1
            if not standard:
                masks += audit["redactions"]
            pair.append(audit)
        if len(pair) == 2:
            paired.append(pair)
    if not paired:
        raise ValueError("No common accepted traffic")
    costs = [sum(row[i]["estimated_max_usd"] for row in paired) for i in (0, 1)]
    latency = [mean(row[i]["modeled_ms"] for row in paired) for i in (0, 1)]
    return {"requests": size, "complex_share": share, "paired": len(paired),
            "standard": dict(decisions[0]), "routed": dict(decisions[1]),
            "routed_redactions": masks, "standard_usd": round(costs[0], 6),
            "routed_usd": round(costs[1], 6), "savings_pct": round(100*(1-costs[1]/costs[0]), 2),
            "standard_mean_ms": round(latency[0]), "routed_mean_ms": round(latency[1])}


if __name__ == "__main__":
    rows = [replay(i / 10) for i in range(11)]
    (ROOT / "results.json").write_text(json.dumps(rows, indent=2) + "\n")
    print(json.dumps(rows[4], indent=2))
    print([r["savings_pct"] for r in rows])
