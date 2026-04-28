"""Pydantic models for the code evaluation system."""

from typing import Any, Literal
from pydantic import BaseModel, Field


class TestCase(BaseModel):
    """A single test case for a problem."""

    name: str
    input: Any
    expected: Any
    timeout_ms: int = 5000


class Problem(BaseModel):
    """Problem definition with tests and reference solutions."""

    id: str
    title: str
    difficulty: Literal["easy", "medium", "hard"]
    statement: str  # markdown
    tests: list[TestCase]
    reference_solutions: dict[str, str]  # {"java": "...", "python": "..."}


class Submission(BaseModel):
    """Code submission for evaluation."""

    problem_id: str
    language: Literal["java", "python"]
    code: str
    source: str = "user"  # e.g., "gpt-4o", "claude-sonnet-4", "user"


class TestResult(BaseModel):
    """Result of a single test case execution."""

    test_name: str
    passed: bool
    expected: Any
    actual: Any | None
    error: str | None = None


class ExecutionResult(BaseModel):
    """Result of executing code in the sandbox."""

    status: Literal["passed", "failed", "compile_error", "runtime_error", "timeout"]
    tests_passed: int
    tests_total: int
    test_results: list[TestResult]
    runtime_ms: float | None = None
    stderr: str | None = None


class JudgeScore(BaseModel):
    """Score for a single criterion from the LLM judge."""

    criterion: Literal["correctness_reasoning", "efficiency", "quality", "style"]
    reasoning: str  # Must come before score in reasoning
    score: int = Field(ge=1, le=5)  # 1-5 scale
    confidence: float = Field(ge=0.0, le=1.0)  # 0-1


class EvaluationReport(BaseModel):
    """Complete evaluation of a code submission."""

    submission: Submission
    execution: ExecutionResult
    judge: dict[str, JudgeScore] | None = None  # None if judge unavailable
    overall_score: float
    cost_usd: float
    latency_ms: float
