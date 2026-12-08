"""Run the labeled fixtures locally and print reproducible evaluation results."""

import asyncio
import json
import statistics
import time

from backend.analysis import RULES, analyze, score
from backend.fixtures import FIXTURES, demo_snapshot
from backend.recommendations import FIELDS, GuidanceIndex, query_for, recommend

TRIALS = 50


async def main():
    fixtures = json.loads(FIXTURES.read_text(encoding="utf-8"))
    index = GuidanceIndex()
    timings = []
    cases = {}
    tp = fp = fn = valid = grounded = total = 0
    for name, definition in fixtures.items():
        snapshot = demo_snapshot(name)
        expected = set(definition["expected"])
        for _ in range(TRIALS):
            started = time.perf_counter()
            analysis = analyze(snapshot)
            assessment = score(analysis)
            roadmap = await recommend(analysis.findings, index)
            timings.append((time.perf_counter() - started) * 1000)
        predicted = {finding.rule_id for finding in analysis.findings}
        tp += len(expected & predicted)
        fp += len(predicted - expected)
        fn += len(expected - predicted)
        cases[name] = {
            "score": assessment["overall"],
            "assessed_categories": sorted(analysis.assessed),
            "expected_rules": sorted(expected),
            "unexpected_rules": sorted(predicted - expected),
            "missed_rules": sorted(expected - predicted),
        }
        for item in roadmap:
            total += 1
            valid += all(item[field] and isinstance(item[field], str) for field in FIELDS)
            retrieved = index.retrieve(query_for(item["rule_id"]))
            grounded += any(
                passage["id"] == item["reference"]["id"]
                and all(item[field] == passage[field] for field in FIELDS)
                for passage in retrieved
            )

    top_one = top_three = 0
    for rule_id, rule in RULES.items():
        ranked = [item["id"] for item in index.retrieve(query_for(rule_id))]
        top_one += rule.guidance == ranked[0]
        top_three += rule.guidance in ranked
        if rule.guidance != ranked[0]:
            print(f"Top-1 miss for {rule_id}: expected {rule.guidance}, retrieved {ranked[0]}")
    print(
        json.dumps(
            {
                "cases": cases,
                "static": {
                    "true_positive": tp,
                    "false_positive": fp,
                    "false_negative": fn,
                    "precision": tp / (tp + fp),
                    "recall": tp / (tp + fn),
                },
                "retrieval": {"top_1": top_one, "top_3": top_three, "queries": len(RULES)},
                "recommendations": {
                    "field_valid": valid,
                    "exactly_grounded": grounded,
                    "count": total,
                },
                "warm_local_processing_ms": {
                    "median": round(statistics.median(timings), 2),
                    "p95": round(statistics.quantiles(timings, n=100, method="inclusive")[94], 2),
                    "runs": len(timings),
                },
            },
            indent=2,
        )
    )


if __name__ == "__main__":
    asyncio.run(main())
