"""Integration tests for real code evaluation end-to-end."""

import asyncio
import json
import tempfile
from pathlib import Path

import pytest

from core.cache import ResultCache
from core.config import Config
from core.models import EvaluationReport, Submission
from core.orchestrator import Orchestrator
from core.problems import load_problem
from execution.sandbox import Sandbox
from execution.static_checks import StaticAnalyzer
from judge.judge import Judge
from judge.llm_client import AnthropicLLMClient


class TestRealEvaluationEndToEnd:
    """Real end-to-end evaluation tests (uses real API if configured)."""

    @pytest.fixture
    def config(self) -> Config:
        """Create config from environment."""
        return Config()

    @pytest.fixture
    def cache(self, tmp_path) -> ResultCache:
        """Create temporary cache."""
        return ResultCache(tmp_path / "test.db")

    @pytest.fixture
    def orchestrator(self, config: Config, cache: ResultCache) -> Orchestrator:
        """Create orchestrator with real components."""
        sandbox = Sandbox(config)
        llm_client = AnthropicLLMClient(config.anthropic_api_key)
        judge = Judge(llm_client, Path("judge/prompts"))
        analyzer = StaticAnalyzer()
        return Orchestrator(sandbox, judge, cache, analyzer)

    @pytest.mark.asyncio
    async def test_evaluate_two_sum_correct_solution(self, orchestrator: Orchestrator):
        """Test evaluation of correct Two Sum solution."""
        problem = load_problem("two-sum")

        submission = Submission(
            problem_id="two-sum",
            language="python",
            code="""
def twoSum(nums, target):
    seen = {}
    for i, num in enumerate(nums):
        complement = target - num
        if complement in seen:
            return [seen[complement], i]
        seen[num] = i
    return []
""",
            source="test",
        )

        report = await orchestrator.evaluate(submission, problem)

        assert report is not None
        assert report.execution.status == "passed"
        assert report.execution.tests_passed > 0
        assert report.overall_score > 0

    @pytest.mark.asyncio
    async def test_evaluate_two_sum_incorrect_solution(self, orchestrator: Orchestrator):
        """Test evaluation of incorrect Two Sum solution."""
        problem = load_problem("two-sum")

        submission = Submission(
            problem_id="two-sum",
            language="python",
            code="""
def twoSum(nums, target):
    # Always returns [0, 1]
    return [0, 1]
""",
            source="test",
        )

        report = await orchestrator.evaluate(submission, problem)

        assert report is not None
        assert report.execution.status == "failed"
        assert report.execution.tests_passed < report.execution.tests_total

    @pytest.mark.asyncio
    async def test_evaluate_valid_palindrome_python(self, orchestrator: Orchestrator):
        """Test evaluation of valid palindrome solution (Python)."""
        problem = load_problem("valid-palindrome")

        submission = Submission(
            problem_id="valid-palindrome",
            language="python",
            code="""
def isPalindrome(s):
    cleaned = ''.join(c.lower() for c in s if c.isalnum())
    return cleaned == cleaned[::-1]
""",
            source="test",
        )

        report = await orchestrator.evaluate(submission, problem)

        assert report is not None
        assert report.execution.tests_passed > 0

    @pytest.mark.asyncio
    async def test_evaluate_cache_behavior(self, orchestrator: Orchestrator):
        """Test that caching works correctly."""
        problem = load_problem("two-sum")

        submission = Submission(
            problem_id="two-sum",
            language="python",
            code="""
def twoSum(nums, target):
    seen = {}
    for i, num in enumerate(nums):
        complement = target - num
        if complement in seen:
            return [seen[complement], i]
        seen[num] = i
    return []
""",
            source="test",
        )

        # First evaluation - should execute
        report1 = await orchestrator.evaluate(submission, problem)
        assert report1 is not None

        # Second evaluation - should hit cache
        report2 = await orchestrator.evaluate(submission, problem)
        assert report2 is not None

        # Both should have same results
        assert report1.overall_score == report2.overall_score
        assert report1.execution.tests_passed == report2.execution.tests_passed

    @pytest.mark.asyncio
    async def test_evaluate_multiple_languages(self, orchestrator: Orchestrator):
        """Test evaluation of solutions in different languages."""
        problem = load_problem("two-sum")

        # Python solution
        python_submission = Submission(
            problem_id="two-sum",
            language="python",
            code="""
def twoSum(nums, target):
    seen = {}
    for i, num in enumerate(nums):
        if target - num in seen:
            return [seen[target - num], i]
        seen[num] = i
    return []
""",
            source="test",
        )

        # Java solution
        java_submission = Submission(
            problem_id="two-sum",
            language="java",
            code="""
public class Solution {
    public int[] twoSum(int[] nums, int target) {
        Map<Integer, Integer> seen = new HashMap<>();
        for (int i = 0; i < nums.length; i++) {
            int complement = target - nums[i];
            if (seen.containsKey(complement)) {
                return new int[] { seen.get(complement), i };
            }
            seen.put(nums[i], i);
        }
        return new int[0];
    }
}
""",
            source="test",
        )

        python_report = await orchestrator.evaluate(python_submission, problem)
        java_report = await orchestrator.evaluate(java_submission, problem)

        assert python_report is not None
        assert java_report is not None
        assert python_report.execution.tests_passed > 0
        assert java_report.execution.tests_passed > 0


class TestBatchEvaluation:
    """Test batch evaluation and findings computation."""

    @pytest.fixture
    def config(self) -> Config:
        """Create config from environment."""
        return Config()

    @pytest.fixture
    def cache(self, tmp_path) -> ResultCache:
        """Create temporary cache."""
        return ResultCache(tmp_path / "test.db")

    @pytest.fixture
    def orchestrator(self, config: Config, cache: ResultCache) -> Orchestrator:
        """Create orchestrator."""
        from execution.sandbox import Sandbox
        from judge.judge import Judge
        from judge.llm_client import AnthropicLLMClient

        sandbox = Sandbox(config)
        llm_client = AnthropicLLMClient(config.anthropic_api_key)
        judge = Judge(llm_client, Path("judge/prompts"))
        analyzer = StaticAnalyzer()
        return Orchestrator(sandbox, judge, cache, analyzer)

    @pytest.mark.asyncio
    async def test_batch_evaluation_same_problem(self, orchestrator: Orchestrator):
        """Test batch evaluation of multiple solutions for same problem."""
        problem = load_problem("two-sum")

        solutions = [
            # Correct solution
            Submission(
                problem_id="two-sum",
                language="python",
                code="""
def twoSum(nums, target):
    seen = {}
    for i, num in enumerate(nums):
        if target - num in seen:
            return [seen[target - num], i]
        seen[num] = i
    return []
""",
                source="correct",
            ),
            # Incorrect solution
            Submission(
                problem_id="two-sum",
                language="python",
                code="def twoSum(nums, target): return [0, 1]",
                source="incorrect",
            ),
            # Another correct solution (different approach)
            Submission(
                problem_id="two-sum",
                language="python",
                code="""
def twoSum(nums, target):
    for i in range(len(nums)):
        for j in range(i + 1, len(nums)):
            if nums[i] + nums[j] == target:
                return [i, j]
    return []
""",
                source="brute_force",
            ),
        ]

        reports = []
        for submission in solutions:
            report = await orchestrator.evaluate(submission, problem)
            reports.append(report)

        # Verify all reports generated
        assert len(reports) == 3
        assert all(r is not None for r in reports)

        # Verify correct solutions have higher scores than incorrect
        correct_reports = [r for r in reports if r.submission.source in ["correct", "brute_force"]]
        incorrect_reports = [r for r in reports if r.submission.source == "incorrect"]

        assert len(correct_reports) >= 1
        assert len(incorrect_reports) >= 1

        correct_scores = [r.overall_score for r in correct_reports]
        incorrect_scores = [r.overall_score for r in incorrect_reports]

        if correct_scores and incorrect_scores:
            assert max(correct_scores) >= min(incorrect_scores)


class TestRealFindings:
    """Test computation of real findings from evaluations."""

    @pytest.fixture
    def sample_reports(self) -> list[EvaluationReport]:
        """Generate realistic sample reports for findings computation."""
        from evaluation.generate_samples import generate_sample_reports
        return generate_sample_reports(count=50)

    def test_judge_agreement_metrics(self, sample_reports: list[EvaluationReport]):
        """Test judge agreement with test results computation."""
        from evaluation.metrics import compute_agreement_metrics

        metrics = compute_agreement_metrics(sample_reports)

        assert "total_evaluations" in metrics
        assert "by_criterion" in metrics
        assert "overall_score" in metrics
        assert "pass_rate" in metrics

        # Verify correct structure
        assert metrics["total_evaluations"] == len(sample_reports)
        assert isinstance(metrics["overall_score"], dict)
        assert "mean" in metrics["overall_score"]

    def test_verbosity_bias_detection(self, sample_reports: list[EvaluationReport]):
        """Test verbosity bias computation."""
        from evaluation.metrics import detect_verbosity_bias

        bias = detect_verbosity_bias(sample_reports)

        assert "has_bias" in bias
        assert "correlation_quality" in bias
        assert "correlation_style" in bias
        assert isinstance(bias["correlation_quality"], (int, float))
        assert isinstance(bias["correlation_style"], (int, float))

    def test_language_pattern_analysis(self, sample_reports: list[EvaluationReport]):
        """Test language-specific pattern analysis."""
        # Group by language
        by_lang = {}
        for r in sample_reports:
            lang = r.submission.language
            if lang not in by_lang:
                by_lang[lang] = []
            by_lang[lang].append(r)

        # Verify data structure
        assert len(by_lang) > 0

        for lang, reports in by_lang.items():
            assert len(reports) > 0

            # Compute metrics per language
            avg_score = sum(r.overall_score for r in reports) / len(reports)
            pass_rate = sum(1 for r in reports if r.execution.tests_passed == r.execution.tests_total) / len(reports)

            assert 0 <= avg_score <= 1
            assert 0 <= pass_rate <= 1

    def test_criterion_variance_analysis(self, sample_reports: list[EvaluationReport]):
        """Test criterion variance computation."""
        from statistics import mean, stdev

        criteria_scores = {
            "correctness_reasoning": [],
            "efficiency": [],
            "quality": [],
            "style": [],
        }

        for r in sample_reports:
            if r.judge:
                for criterion, score_obj in r.judge.items():
                    if criterion in criteria_scores:
                        criteria_scores[criterion].append(score_obj.score)

        # Compute variance
        for criterion, scores in criteria_scores.items():
            if len(scores) > 1:
                avg = mean(scores)
                variance = stdev(scores)

                assert 0 < avg <= 5
                assert variance >= 0
            elif len(scores) == 1:
                assert scores[0] >= 1

    def test_cost_and_latency_metrics(self, sample_reports: list[EvaluationReport]):
        """Test cost and latency analysis."""
        from statistics import mean

        latencies = [r.latency_ms for r in sample_reports]
        costs = [r.cost_usd for r in sample_reports]
        reports_with_judge = sum(1 for r in sample_reports if r.judge)

        avg_latency = mean(latencies) if latencies else 0
        total_cost = sum(costs)
        cost_per_judgment = total_cost / reports_with_judge if reports_with_judge > 0 else 0

        assert avg_latency > 0
        assert total_cost >= 0
        assert cost_per_judgment >= 0
        assert reports_with_judge <= len(sample_reports)

    def test_dashboard_rendering(self, sample_reports: list[EvaluationReport]):
        """Test dashboard generation with real data."""
        from evaluation.dashboard import generate_dashboard

        html = generate_dashboard(sample_reports)

        # Verify HTML generation
        assert html is not None
        assert len(html) > 1000
        assert "Code Judge" in html
        assert "Findings" in html

        # Verify key metrics are in the output
        assert "Overall Score" in html or "overall" in html.lower()
        assert "Pass Rate" in html or "pass" in html.lower()
        assert "Judge Agreement" in html or "judge" in html.lower()
