"""Tests for the judge layer."""

import asyncio
import json
from pathlib import Path

import pytest

from core.models import ExecutionResult, Submission, TestResult, JudgeScore
from judge.judge import Judge
from judge.llm_client import MockLLMClient
from judge.rubrics import get_rubric, format_rubric_for_prompt


class TestRubrics:
    """Test rubric system."""

    def test_get_correctness_rubric(self) -> None:
        """Test correctness rubric retrieval."""
        rubric = get_rubric("correctness_reasoning")
        assert len(rubric) == 5
        assert 1 in rubric
        assert 5 in rubric
        assert "does not compile" in rubric[1].lower()

    def test_get_efficiency_rubric(self) -> None:
        """Test efficiency rubric retrieval."""
        rubric = get_rubric("efficiency")
        assert len(rubric) == 5
        assert "exponential" in rubric[1].lower()
        assert "optimal" in rubric[5].lower()

    def test_get_quality_rubric(self) -> None:
        """Test quality rubric retrieval."""
        rubric = get_rubric("quality")
        assert len(rubric) == 5
        assert "poorly organized" in rubric[1].lower()
        assert "well-organized" in rubric[4].lower()

    def test_get_style_rubric(self) -> None:
        """Test style rubric retrieval."""
        rubric = get_rubric("style")
        assert len(rubric) == 5
        assert "conventions" in rubric[1].lower()
        assert "idioms" in rubric[5].lower()

    def test_format_rubric_for_prompt(self) -> None:
        """Test rubric formatting for prompts."""
        formatted = format_rubric_for_prompt("quality")
        assert "QUALITY" in formatted
        assert "1:" in formatted
        assert "5:" in formatted
        assert "\n" in formatted

    def test_invalid_criterion(self) -> None:
        """Test retrieval of invalid criterion."""
        rubric = get_rubric("invalid_criterion")
        assert len(rubric) == 0


class TestJudgeScores:
    """Test JudgeScore model."""

    def test_create_judge_score(self) -> None:
        """Test JudgeScore creation."""
        score = JudgeScore(
            criterion="quality",
            score=4,
            reasoning="Good code",
            confidence=0.9,
        )
        assert score.criterion == "quality"
        assert score.score == 4
        assert score.reasoning == "Good code"
        assert score.confidence == 0.9

    def test_judge_score_validation_score_range(self) -> None:
        """Test JudgeScore score range validation."""
        with pytest.raises(ValueError):
            JudgeScore(
                criterion="quality",
                score=6,  # Out of range
                reasoning="Test",
                confidence=0.5,
            )

        with pytest.raises(ValueError):
            JudgeScore(
                criterion="quality",
                score=0,  # Out of range
                reasoning="Test",
                confidence=0.5,
            )

    def test_judge_score_validation_confidence_range(self) -> None:
        """Test JudgeScore confidence range validation."""
        with pytest.raises(ValueError):
            JudgeScore(
                criterion="quality",
                score=3,
                reasoning="Test",
                confidence=1.5,  # Out of range
            )

        with pytest.raises(ValueError):
            JudgeScore(
                criterion="quality",
                score=3,
                reasoning="Test",
                confidence=-0.1,  # Out of range
            )


class TestJudge:
    """Test the Judge class."""

    @pytest.fixture
    def mock_client(self) -> MockLLMClient:
        """Create a mock LLM client with predefined responses."""
        responses = {
            "CORRECTNESS": json.dumps(
                {
                    "criterion": "correctness_reasoning",
                    "score": 5,
                    "reasoning": "All tests pass",
                    "confidence": 0.95,
                }
            ),
            "EFFICIENCY": json.dumps(
                {
                    "criterion": "efficiency",
                    "score": 4,
                    "reasoning": "O(n) solution, optimal",
                    "confidence": 0.9,
                }
            ),
            "CODE QUALITY": json.dumps(
                {
                    "criterion": "quality",
                    "score": 4,
                    "reasoning": "Clear and well-organized",
                    "confidence": 0.85,
                }
            ),
            "CODE STYLE": json.dumps(
                {
                    "criterion": "style",
                    "score": 5,
                    "reasoning": "Follows Python conventions",
                    "confidence": 0.92,
                }
            ),
        }
        return MockLLMClient(responses)

    @pytest.fixture
    def judge(self, mock_client: MockLLMClient) -> Judge:
        """Create a Judge instance with mock client."""
        return Judge(mock_client, prompts_dir=Path("judge/prompts"))

    @pytest.fixture
    def passing_execution(self) -> ExecutionResult:
        """Create a passing execution result."""
        return ExecutionResult(
            status="passed",
            tests_passed=4,
            tests_total=4,
            test_results=[
                TestResult(test_name="test1", passed=True, expected=1, actual=1, error=None),
                TestResult(test_name="test2", passed=True, expected=2, actual=2, error=None),
                TestResult(test_name="test3", passed=True, expected=3, actual=3, error=None),
                TestResult(test_name="test4", passed=True, expected=4, actual=4, error=None),
            ],
            runtime_ms=5.2,
        )

    @pytest.fixture
    def submission(self) -> Submission:
        """Create a sample submission."""
        return Submission(
            problem_id="two-sum",
            language="python",
            code="def twoSum(nums, target):\n    return [0, 1]",
            source="user",
        )

    def test_judge_initialization(self, judge: Judge) -> None:
        """Test Judge initialization."""
        assert judge.llm_client is not None
        assert judge.prompts_dir == Path("judge/prompts")

    def test_judge_loads_prompts(self, judge: Judge) -> None:
        """Test that Judge loads prompt templates."""
        # Prompts should be loaded if files exist
        # Since we may not have the files in test env, just check it doesn't crash
        assert isinstance(judge.prompts, dict)

    @pytest.mark.asyncio
    async def test_judge_single_criterion(
        self, judge: Judge, submission: Submission, passing_execution: ExecutionResult
    ) -> None:
        """Test evaluation of a single criterion."""
        score = await judge._evaluate_criterion(
            "quality",
            submission,
            passing_execution,
            "Two Sum problem",
            "2 <= n <= 10^4",
        )

        assert score is not None
        assert score.criterion == "quality"
        assert 1 <= score.score <= 5
        assert 0.0 <= score.confidence <= 1.0
        assert len(score.reasoning) > 0

    @pytest.mark.asyncio
    async def test_judge_all_criteria(
        self, judge: Judge, submission: Submission, passing_execution: ExecutionResult
    ) -> None:
        """Test evaluation across all criteria."""
        scores = await judge.judge(
            submission,
            passing_execution,
            "Two Sum problem",
            "2 <= n <= 10^4",
        )

        assert scores is not None
        assert len(scores) > 0

        # All criteria should have scores
        for criterion in Judge.CRITERIA:
            if criterion in scores:
                score = scores[criterion]
                assert 1 <= score.score <= 5
                assert 0.0 <= score.confidence <= 1.0

    @pytest.mark.asyncio
    async def test_judge_handles_failing_execution(
        self, judge: Judge, submission: Submission
    ) -> None:
        """Test Judge with failing test cases."""
        failing_execution = ExecutionResult(
            status="failed",
            tests_passed=2,
            tests_total=4,
            test_results=[
                TestResult(test_name="test1", passed=True, expected=1, actual=1, error=None),
                TestResult(test_name="test2", passed=False, expected=2, actual=3, error=None),
                TestResult(test_name="test3", passed=False, expected=3, actual=4, error=None),
                TestResult(test_name="test4", passed=True, expected=4, actual=4, error=None),
            ],
            runtime_ms=10.5,
        )

        scores = await judge.judge(
            submission, failing_execution, "Two Sum problem", "2 <= n <= 10^4"
        )

        assert scores is not None
        # Judge should still return scores for failing executions
        assert isinstance(scores, dict)
        assert len(scores) > 0

    @pytest.mark.asyncio
    async def test_judge_handles_timeout(self, judge: Judge, submission: Submission) -> None:
        """Test Judge with timeout execution."""
        timeout_execution = ExecutionResult(
            status="timeout",
            tests_passed=0,
            tests_total=4,
            test_results=[],
            stderr="Execution timed out",
        )

        scores = await judge.judge(
            submission, timeout_execution, "Two Sum problem", "2 <= n <= 10^4"
        )

        # Should still return scores (even if low)
        assert scores is not None

    @pytest.mark.asyncio
    async def test_judge_handles_compile_error(
        self, judge: Judge, submission: Submission
    ) -> None:
        """Test Judge with compile error."""
        compile_error_execution = ExecutionResult(
            status="compile_error",
            tests_passed=0,
            tests_total=4,
            test_results=[],
            stderr="SyntaxError: invalid syntax",
        )

        scores = await judge.judge(
            submission, compile_error_execution, "Two Sum problem", "2 <= n <= 10^4"
        )

        assert scores is not None

    def test_format_test_results_passing(self) -> None:
        """Test formatting of passing test results."""
        execution = ExecutionResult(
            status="passed",
            tests_passed=2,
            tests_total=2,
            test_results=[
                TestResult(test_name="test1", passed=True, expected=1, actual=1, error=None),
                TestResult(test_name="test2", passed=True, expected=2, actual=2, error=None),
            ],
            runtime_ms=5.0,
        )

        formatted = Judge._format_test_results(execution)

        assert "passed" in formatted.lower()
        assert "2/2" in formatted
        assert "test1" in formatted
        assert "✓" in formatted

    def test_format_test_results_failing(self) -> None:
        """Test formatting of failing test results."""
        execution = ExecutionResult(
            status="failed",
            tests_passed=1,
            tests_total=2,
            test_results=[
                TestResult(test_name="test1", passed=True, expected=1, actual=1, error=None),
                TestResult(test_name="test2", passed=False, expected=2, actual=3, error="Mismatch"),
            ],
            runtime_ms=5.0,
        )

        formatted = Judge._format_test_results(execution)

        assert "1/2" in formatted
        assert "test2" in formatted
        assert "Expected: 2" in formatted
        assert "Actual: 3" in formatted
        assert "✗" in formatted

    @pytest.mark.asyncio
    async def test_judge_parallel_execution(
        self, submission: Submission, passing_execution: ExecutionResult
    ) -> None:
        """Test that Judge evaluates criteria in parallel."""
        import time

        mock_client = MockLLMClient()
        judge = Judge(mock_client, prompts_dir=Path("judge/prompts"))

        start = time.time()
        scores = await judge.judge(
            submission, passing_execution, "Two Sum problem", "2 <= n <= 10^4"
        )
        elapsed = time.time() - start

        # With parallelization, should be faster than sequential
        # (though timing can vary, this is a basic check)
        assert elapsed < 5.0  # Should be reasonably fast
        assert scores is not None

    @pytest.mark.asyncio
    async def test_judge_graceful_degradation_on_error(
        self, submission: Submission, passing_execution: ExecutionResult
    ) -> None:
        """Test that Judge continues even if one criterion fails."""

        class FailingMockClient(MockLLMClient):
            def complete(self, prompt: str, temperature: float = 0.3) -> str:
                if "QUALITY" in prompt:
                    raise ValueError("Simulated API error")
                return json.dumps(
                    {
                        "criterion": "correctness_reasoning",
                        "score": 4,
                        "reasoning": "Test",
                        "confidence": 0.8,
                    }
                )

        judge = Judge(FailingMockClient(), prompts_dir=Path("judge/prompts"))
        scores = await judge.judge(
            submission, passing_execution, "Two Sum problem", "2 <= n <= 10^4"
        )

        # Should still return some scores despite one criterion failing
        assert scores is not None
        assert len(scores) > 0
