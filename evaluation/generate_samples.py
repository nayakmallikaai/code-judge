"""Generate sample evaluation reports for testing and demonstration."""

import random

from core.models import EvaluationReport, ExecutionResult, JudgeScore, TestResult


def generate_sample_reports(count: int = 50) -> list[EvaluationReport]:
    """Generate realistic sample evaluation reports."""
    problems = ["two-sum", "valid-palindrome", "longest-substring", "group-anagrams"]
    languages = ["python", "java"]
    sources = ["gpt-4o", "claude", "leetcode", "student"]

    reports = []

    for _ in range(count):
        problem_id = random.choice(problems)
        language = random.choice(languages)
        source = random.choice(sources)

        # Simulate varied test results
        test_pass_rate = random.choice([0.0, 0.25, 0.5, 0.75, 1.0])
        tests_total = random.randint(5, 10)
        tests_passed = int(tests_total * test_pass_rate)

        # Create test results
        test_results = []
        for j in range(tests_total):
            passed = j < tests_passed
            test_results.append(
                TestResult(
                    test_name=f"test_{j}",
                    passed=passed,
                    expected=j * 10,
                    actual=(j * 10) if passed else (j * 10 + random.randint(1, 5)),
                    error=None if passed else "Wrong answer",
                )
            )

        # Create execution result
        exec_result = ExecutionResult(
            status="passed" if test_pass_rate == 1.0 else "failed",
            tests_passed=tests_passed,
            tests_total=tests_total,
            test_results=test_results,
            runtime_ms=random.uniform(50, 2000),
        )

        # Create judge scores (may be None if "judge API failed")
        judge_scores = None
        if random.random() > 0.2:  # 80% have judge scores
            judge_scores = {
                "correctness_reasoning": JudgeScore(
                    criterion="correctness_reasoning",
                    score=max(1, int(test_pass_rate * 5)),
                    reasoning=f"Code passes {test_pass_rate*100:.0f}% of tests",
                    confidence=random.uniform(0.7, 0.99),
                ),
                "efficiency": JudgeScore(
                    criterion="efficiency",
                    score=random.randint(2, 5),
                    reasoning="Algorithm complexity is reasonable",
                    confidence=random.uniform(0.6, 0.95),
                ),
                "quality": JudgeScore(
                    criterion="quality",
                    score=random.randint(2, 5),
                    reasoning="Code organization could be improved",
                    confidence=random.uniform(0.65, 0.95),
                ),
                "style": JudgeScore(
                    criterion="style",
                    score=random.randint(2, 5),
                    reasoning="Follows language conventions",
                    confidence=random.uniform(0.6, 0.95),
                ),
            }

        # Compute overall score
        if judge_scores:
            correctness_norm = test_pass_rate
            efficiency_norm = (judge_scores["efficiency"].score - 1) / 4
            quality_norm = (judge_scores["quality"].score - 1) / 4
            style_norm = (judge_scores["style"].score - 1) / 4

            overall_score = (
                0.4 * correctness_norm
                + 0.2 * efficiency_norm
                + 0.2 * quality_norm
                + 0.2 * style_norm
            )
        else:
            overall_score = test_pass_rate

        report = EvaluationReport(
            submission={
                "problem_id": problem_id,
                "language": language,
                "code": f"def solution():\n    pass  # {source} submission",
                "source": source,
            },
            execution=exec_result,
            judge=judge_scores,
            overall_score=overall_score,
            cost_usd=0.0005 if judge_scores else 0.0,
            latency_ms=random.uniform(500, 5000),
        )

        reports.append(report)

    return reports
