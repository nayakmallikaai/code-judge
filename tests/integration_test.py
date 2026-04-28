#!/usr/bin/env python
"""
Integration test script for real end-to-end evaluation.

This script tests the entire evaluation pipeline with real code submissions
and generates real findings without relying on mocks or samples.

Usage:
    python tests/integration_test.py

Requirements:
    - Valid ANTHROPIC_API_KEY in .env file
    - Docker running (for sandbox execution)
"""

import asyncio
from pathlib import Path

from core.cache import ResultCache
from core.config import Config
from core.models import Submission
from core.orchestrator import Orchestrator
from core.problems import load_problem
from execution.sandbox import Sandbox
from execution.static_checks import StaticAnalyzer
from judge.judge import Judge
from judge.llm_client import AnthropicLLMClient


async def test_real_evaluation():
    """Run real evaluation tests end-to-end."""
    print("=" * 60)
    print("CODE JUDGE - REAL EVALUATION INTEGRATION TEST")
    print("=" * 60)

    # Initialize components
    config = Config()

    if not config.anthropic_api_key or config.anthropic_api_key == "your-api-key-here":
        print("\n❌ ERROR: Valid ANTHROPIC_API_KEY not configured")
        print("   Set ANTHROPIC_API_KEY in .env file")
        print("   Get one from: https://console.anthropic.com")
        return False

    print("\n✓ Config loaded")
    print(f"  - LLM Model: {config.llm_model}")
    print(f"  - LLM Provider: {config.llm_provider}")

    # Create cache
    cache_path = Path(".cache/test_integration.db")
    cache_path.parent.mkdir(exist_ok=True)
    cache = ResultCache(cache_path)
    print("✓ Cache initialized")

    # Create orchestrator
    sandbox = Sandbox()
    llm_client = AnthropicLLMClient(config.anthropic_api_key)
    judge = Judge(llm_client, Path("judge/prompts"))
    analyzer = StaticAnalyzer()
    orchestrator = Orchestrator(sandbox, judge, cache, analyzer)
    print("✓ Orchestrator initialized")

    # Test cases
    test_cases = [
        {
            "name": "Two Sum - Correct Solution",
            "problem_id": "two-sum",
            "language": "python",
            "code": """
def twoSum(nums, target):
    seen = {}
    for i, num in enumerate(nums):
        complement = target - num
        if complement in seen:
            return [seen[complement], i]
        seen[num] = i
    return []
""",
            "expected_pass": True,
        },
        {
            "name": "Two Sum - Incorrect Solution",
            "problem_id": "two-sum",
            "language": "python",
            "code": "def twoSum(nums, target): return [0, 1]",
            "expected_pass": False,
        },
        {
            "name": "Valid Palindrome - Correct",
            "problem_id": "valid-palindrome",
            "language": "python",
            "code": """
def isPalindrome(s):
    cleaned = ''.join(c.lower() for c in s if c.isalnum())
    return cleaned == cleaned[::-1]
""",
            "expected_pass": True,
        },
    ]

    print("\n" + "=" * 60)
    print("RUNNING REAL EVALUATIONS")
    print("=" * 60)

    reports = []
    results = []

    for i, test_case in enumerate(test_cases, 1):
        print(f"\n[{i}/{len(test_cases)}] {test_case['name']}")
        print("-" * 50)

        try:
            problem = load_problem(test_case["problem_id"])
            submission = Submission(
                problem_id=test_case["problem_id"],
                language=test_case["language"],
                code=test_case["code"],
                source="integration-test",
            )

            report = await orchestrator.evaluate(submission, problem)
            reports.append(report)

            # Check expectations
            passed_all = report.execution.tests_passed == report.execution.tests_total
            expected = test_case["expected_pass"]

            status = "✓ PASS" if passed_all == expected else "✗ FAIL"
            results.append(passed_all == expected)

            print(f"  Status: {status}")
            print(f"  Tests: {report.execution.tests_passed}/{report.execution.tests_total}")
            print(f"  Overall Score: {report.overall_score:.2f}")

            if report.judge:
                print(f"  Judge Scores:")
                for criterion, score in report.judge.items():
                    print(f"    - {criterion}: {score.score}/5 (confidence: {score.confidence:.2f})")
            else:
                print(f"  Judge: No scores (API unavailable)")

        except Exception as e:
            print(f"  ❌ Error: {str(e)}")
            results.append(False)

    # Compute real findings
    print("\n" + "=" * 60)
    print("REAL FINDINGS FROM EVALUATIONS")
    print("=" * 60)

    if reports:
        from evaluation.metrics import compute_agreement_metrics, detect_verbosity_bias

        # Judge agreement
        metrics = compute_agreement_metrics(reports)
        print("\n📊 Agreement Metrics:")
        print(f"  Total Evaluations: {metrics['total_evaluations']}")
        if "overall_score" in metrics:
            print(f"  Avg Overall Score: {metrics['overall_score']['mean']:.2f}")

        # Verbosity bias
        verbosity = detect_verbosity_bias(reports)
        print("\n🔍 Verbosity Bias:")
        print(f"  Quality vs Code Length: {verbosity['correlation_quality']:.3f}")
        print(f"  Style vs Code Length: {verbosity['correlation_style']:.3f}")
        print(f"  Has Bias: {verbosity['has_bias']}")

        # Language patterns
        by_lang = {}
        for r in reports:
            lang = r.submission.language
            if lang not in by_lang:
                by_lang[lang] = []
            by_lang[lang].append(r)

        print("\n🐍 Language Patterns:")
        for lang, lang_reports in by_lang.items():
            avg_score = sum(r.overall_score for r in lang_reports) / len(lang_reports)
            pass_rate = sum(1 for r in lang_reports if r.execution.tests_passed == r.execution.tests_total) / len(lang_reports)
            print(f"  {lang.upper()}:")
            print(f"    - Count: {len(lang_reports)}")
            print(f"    - Avg Score: {avg_score:.2f}")
            print(f"    - Pass Rate: {pass_rate*100:.1f}%")

        # Cost analysis
        total_cost = sum(r.cost_usd for r in reports)
        reports_with_judge = sum(1 for r in reports if r.judge)
        print("\n💰 Cost & Latency:")
        print(f"  Total Evaluations: {len(reports)}")
        print(f"  Total Cost: ${total_cost:.4f}")
        print(f"  Reports with Judge: {reports_with_judge}/{len(reports)}")

    # Summary
    print("\n" + "=" * 60)
    print("TEST SUMMARY")
    print("=" * 60)
    passed = sum(results)
    total = len(results)
    print(f"\n{'✓ All tests passed!' if all(results) else '❌ Some tests failed!'}")
    print(f"Passed: {passed}/{total}")

    return all(results) and len(reports) > 0


if __name__ == "__main__":
    success = asyncio.run(test_real_evaluation())
    exit(0 if success else 1)
