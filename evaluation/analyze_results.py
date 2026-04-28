"""
Post-evaluation analysis: compute metrics, detect biases, generate dashboard.
"""

import json
from pathlib import Path
from statistics import mean, stdev
from typing import Any

from core.models import EvaluationReport


def analyze_comprehensive_results(results_file: Path) -> None:
    """Analyze comprehensive evaluation results and generate reports."""

    if not results_file.exists():
        print(f"❌ File not found: {results_file}")
        return

    # Load results
    with open(results_file) as f:
        data = json.load(f)

    reports_data = data.get("detailed_reports", [])
    reports = [EvaluationReport(**r) for r in reports_data]

    print("\n" + "="*70)
    print("📈 DETAILED METRICS ANALYSIS")
    print("="*70)

    # =========================================================================
    # 1. JUDGE-TEST CORRELATION
    # =========================================================================
    print("\n1️⃣  JUDGE-TEST CORRELATION")
    print("-" * 70)

    test_pass_rates = []
    judge_correctness_scores = []

    for r in reports:
        if r.execution and r.execution.tests_total > 0:
            pass_rate = r.execution.tests_passed / r.execution.tests_total
            test_pass_rates.append(pass_rate)

            if r.judge and "correctness_reasoning" in r.judge:
                judge_correctness_scores.append(r.judge["correctness_reasoning"].score)

    # Group by pass rate ranges
    ranges = {
        "0%": [r for r in reports if r.execution.tests_passed == 0],
        "1-49%": [r for r in reports if 0 < r.execution.tests_passed / r.execution.tests_total < 0.5 if r.execution.tests_total > 0],
        "50-99%": [r for r in reports if 0.5 <= r.execution.tests_passed / r.execution.tests_total < 1.0 if r.execution.tests_total > 0],
        "100%": [r for r in reports if r.execution.tests_passed == r.execution.tests_total],
    }

    print("\nTest Pass Rate vs Judge Correctness Score:")
    print("Pass Rate | Avg Judge Score | Count | Confidence")
    print("-" * 55)

    for range_label, range_reports in ranges.items():
        if range_reports:
            judge_scores = [
                r.judge["correctness_reasoning"].score
                for r in range_reports
                if r.judge and "correctness_reasoning" in r.judge
            ]
            if judge_scores:
                avg_judge = mean(judge_scores)
                confidence = mean([
                    r.judge["correctness_reasoning"].confidence
                    for r in range_reports
                    if r.judge and "correctness_reasoning" in r.judge
                ])
                print(f"{range_label:9} | {avg_judge:15.2f} | {len(judge_scores):5} | {confidence:.2f}")

    # Compute correlation
    if len(test_pass_rates) == len(judge_correctness_scores) and len(test_pass_rates) > 1:
        correlation = _compute_correlation(test_pass_rates, judge_correctness_scores)
        print(f"\nPearson Correlation (Judge vs Test): {correlation:.3f}")
        if correlation > 0.8:
            print("✅ Strong correlation - Judge reliably assesses correctness")
        elif correlation > 0.6:
            print("✅ Moderate correlation - Judge generally accurate")
        else:
            print("⚠️  Weak correlation - Judge may be inconsistent")

    # =========================================================================
    # 2. CRITERION CONSISTENCY
    # =========================================================================
    print("\n\n2️⃣  CRITERION CONSISTENCY & VARIANCE")
    print("-" * 70)

    criteria_scores = {
        "correctness_reasoning": [],
        "efficiency": [],
        "quality": [],
        "style": [],
    }

    for r in reports:
        if r.judge:
            for criterion, score_obj in r.judge.items():
                if criterion in criteria_scores:
                    criteria_scores[criterion].append(score_obj.score)

    print("\nCriterion      | Mean  | StdDev | Min | Max | Count")
    print("-" * 55)

    for criterion, scores in criteria_scores.items():
        if scores and len(scores) > 1:
            avg = mean(scores)
            std = stdev(scores)
            min_score = min(scores)
            max_score = max(scores)
            print(f"{criterion:14} | {avg:5.2f} | {std:6.2f} | {min_score:3d} | {max_score:3d} | {len(scores):5d}")
        elif scores:
            print(f"{criterion:14} | {scores[0]:5.1f} | {'N/A':6} | {scores[0]:3d} | {scores[0]:3d} | {len(scores):5d}")

    # Variance interpretation
    print("\nVariance Interpretation:")
    print("- Low variance (< 1.0): Judge is consistent, ground truth clear")
    print("- High variance (> 2.0): Subjective criteria, interpretation varies")

    # =========================================================================
    # 3. LATENCY PROFILING
    # =========================================================================
    print("\n\n3️⃣  LATENCY PROFILING")
    print("-" * 70)

    latencies = [r.latency_ms for r in reports if r.latency_ms]
    judge_latencies = [r.latency_ms for r in reports if r.judge and r.latency_ms]
    execution_only_latencies = [r.latency_ms for r in reports if not r.judge and r.latency_ms]

    if latencies:
        sorted_latencies = sorted(latencies)
        p50 = sorted_latencies[len(sorted_latencies) // 2]
        p95 = sorted_latencies[int(len(sorted_latencies) * 0.95)]
        p99 = sorted_latencies[int(len(sorted_latencies) * 0.99)] if len(sorted_latencies) > 100 else sorted_latencies[-1]

        print(f"\nFull Pipeline (with judge):")
        print(f"  Mean:   {mean(judge_latencies) if judge_latencies else 0:.0f}ms")
        print(f"  Median: {p50:.0f}ms")
        print(f"  p95:    {p95:.0f}ms")
        print(f"  p99:    {p99:.0f}ms")
        print(f"  Min:    {min(latencies):.0f}ms")
        print(f"  Max:    {max(latencies):.0f}ms")

        if execution_only_latencies:
            print(f"\nExecution Only (no judge):")
            print(f"  Mean: {mean(execution_only_latencies):.0f}ms")
            print(f"  Min:  {min(execution_only_latencies):.0f}ms")
            print(f"  Max:  {max(execution_only_latencies):.0f}ms")

    # =========================================================================
    # 4. COST ANALYSIS
    # =========================================================================
    print("\n\n4️⃣  COST ANALYSIS")
    print("-" * 70)

    costs = [r.cost_usd for r in reports if r.cost_usd]
    judge_costs = [r.cost_usd for r in reports if r.judge and r.cost_usd]

    if costs:
        total_cost = sum(costs)
        avg_cost = mean(costs)
        judge_count = sum(1 for r in reports if r.judge)

        print(f"\nCost per Evaluation:")
        print(f"  Total: ${total_cost:.6f}")
        print(f"  Mean:  ${avg_cost:.6f}")
        print(f"  Min:   ${min(costs):.6f}")
        print(f"  Max:   ${max(costs):.6f}")

        print(f"\nJudge Cost Breakdown:")
        print(f"  Evaluations with judge: {judge_count}")
        print(f"  Cost per judge eval: ${avg_cost:.6f}")
        print(f"  Cost for 100 evals: ${avg_cost * 100:.4f}")
        print(f"  Cost for 1000 evals: ${avg_cost * 1000:.2f}")

    # =========================================================================
    # 5. SOURCE COMPARISON (if multiple sources)
    # =========================================================================
    print("\n\n5️⃣  SOURCE COMPARISON")
    print("-" * 70)

    by_source = {}
    for r in reports:
        source = r.submission.source
        if source not in by_source:
            by_source[source] = []
        by_source[source].append(r)

    print(f"\nEvaluations by Source ({len(by_source)} sources):")
    print("Source             | Count | Avg Score | Pass Rate | Latency")
    print("-" * 65)

    for source, source_reports in sorted(by_source.items()):
        scores = [r.overall_score for r in source_reports]
        pass_rates = [
            r.execution.tests_passed / r.execution.tests_total
            for r in source_reports
            if r.execution.tests_total > 0
        ]
        latencies_src = [r.latency_ms for r in source_reports if r.latency_ms]

        avg_score = mean(scores) if scores else 0
        avg_pass_rate = mean(pass_rates) if pass_rates else 0
        avg_latency = mean(latencies_src) if latencies_src else 0

        print(f"{source:18} | {len(source_reports):5} | {avg_score:9.2%} | {avg_pass_rate:9.2%} | {avg_latency:7.0f}ms")

    # =========================================================================
    # 6. BIAS DETECTION
    # =========================================================================
    print("\n\n6️⃣  BIAS DETECTION")
    print("-" * 70)

    # Verbosity bias (code length vs quality/style scores)
    code_lengths = [len(r.submission.code) for r in reports]
    quality_scores = [
        r.judge["quality"].score
        for r in reports
        if r.judge and "quality" in r.judge
    ]
    style_scores = [
        r.judge["style"].score
        for r in reports
        if r.judge and "style" in r.judge
    ]

    if code_lengths and (quality_scores or style_scores):
        if quality_scores and len(quality_scores) == len(code_lengths):
            quality_corr = _compute_correlation(code_lengths, quality_scores)
            print(f"\nVerbosity Bias (Code Length vs Quality): {quality_corr:.3f}")
            if abs(quality_corr) > 0.5:
                print("  ⚠️  Strong bias detected - longer code scores higher")
            elif abs(quality_corr) > 0.3:
                print("  ⚠️  Moderate bias detected")
            else:
                print("  ✅ No significant verbosity bias")

        if style_scores and len(style_scores) == len(code_lengths):
            style_corr = _compute_correlation(code_lengths, style_scores)
            print(f"\nVerbosity Bias (Code Length vs Style): {style_corr:.3f}")

    # =========================================================================
    # 7. LANGUAGE PATTERNS (if multiple languages)
    # =========================================================================
    by_language = {}
    for r in reports:
        lang = r.submission.language
        if lang not in by_language:
            by_language[lang] = []
        by_language[lang].append(r)

    if len(by_language) > 1:
        print("\n\n7️⃣  LANGUAGE PATTERNS")
        print("-" * 70)

        print(f"\nMetrics by Language:")
        print("Language | Count | Avg Score | Efficiency | Quality | Style")
        print("-" * 65)

        for lang, lang_reports in sorted(by_language.items()):
            scores = [r.overall_score for r in lang_reports]

            eff_scores = [
                r.judge["efficiency"].score
                for r in lang_reports
                if r.judge and "efficiency" in r.judge
            ]
            qual_scores = [
                r.judge["quality"].score
                for r in lang_reports
                if r.judge and "quality" in r.judge
            ]
            style_scores_lang = [
                r.judge["style"].score
                for r in lang_reports
                if r.judge and "style" in r.judge
            ]

            print(f"{lang:8} | {len(lang_reports):5} | {mean(scores):9.2%} | {mean(eff_scores):10.1f} | {mean(qual_scores):7.1f} | {mean(style_scores_lang):5.1f}")

    # =========================================================================
    # SAVE DETAILED METRICS
    # =========================================================================
    metrics_output = {
        "timestamp": data.get("metadata", {}).get("timestamp"),
        "total_evaluations": len(reports),
        "judge_test_correlation": _compute_correlation(test_pass_rates, judge_correctness_scores) if test_pass_rates and judge_correctness_scores else None,
        "criterion_variance": {
            criterion: round(stdev(scores), 2)
            for criterion, scores in criteria_scores.items()
            if len(scores) > 1
        },
        "latency": {
            "mean_ms": round(mean(latencies), 2) if latencies else None,
            "p95_ms": round(sorted(latencies)[int(len(latencies) * 0.95)], 2) if latencies and len(latencies) > 1 else None,
            "min_ms": round(min(latencies), 2) if latencies else None,
            "max_ms": round(max(latencies), 2) if latencies else None,
        },
        "cost": {
            "total_usd": round(sum(costs), 6) if costs else 0,
            "per_eval_usd": round(mean(costs), 6) if costs else 0,
        },
        "by_source": {
            source: {
                "count": len(source_reports),
                "avg_score": round(mean([r.overall_score for r in source_reports]), 3),
                "pass_rate": round(mean([
                    r.execution.tests_passed / r.execution.tests_total
                    for r in source_reports
                    if r.execution.tests_total > 0
                ]), 3),
            }
            for source, source_reports in by_source.items()
        },
    }

    output_file = results_file.parent / "comprehensive_eval_metrics.json"
    output_file.write_text(json.dumps(metrics_output, indent=2))
    print(f"\n✅ Metrics saved to: {output_file}")


def _compute_correlation(x: list[float], y: list[float]) -> float:
    """Compute Pearson correlation coefficient."""
    if len(x) != len(y) or len(x) < 2:
        return 0.0

    mean_x = sum(x) / len(x)
    mean_y = sum(y) / len(y)

    numerator = sum((x[i] - mean_x) * (y[i] - mean_y) for i in range(len(x)))
    denom_x = sum((xi - mean_x) ** 2 for xi in x) ** 0.5
    denom_y = sum((yi - mean_y) ** 2 for yi in y) ** 0.5

    if denom_x == 0 or denom_y == 0:
        return 0.0

    return numerator / (denom_x * denom_y)


if __name__ == "__main__":
    results_file = Path("comprehensive_eval_results.json")
    analyze_comprehensive_results(results_file)
