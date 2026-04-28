"""Evaluation orchestrator that ties together all components."""

import time
from typing import Optional

from core.cache import ResultCache
from core.models import EvaluationReport, Submission, Problem, ExecutionResult, TestResult
from execution.sandbox import Sandbox
from execution.static_checks import StaticAnalyzer
from judge.judge import Judge


class Orchestrator:
    """Orchestrates the full evaluation pipeline."""

    def __init__(
        self,
        sandbox: Sandbox,
        judge: Judge,
        cache: ResultCache,
        static_analyzer: Optional[StaticAnalyzer] = None,
    ):
        """
        Initialize orchestrator.

        Args:
            sandbox: Sandbox executor
            judge: LLM judge instance
            cache: Result cache
            static_analyzer: Static analyzer (optional, creates default if not provided)
        """
        self.sandbox = sandbox
        self.judge = judge
        self.cache = cache
        self.static_analyzer = static_analyzer or StaticAnalyzer()

    async def evaluate(
        self,
        submission: Submission,
        problem: Problem,
        skip_cache: bool = False,
    ) -> EvaluationReport:
        """
        Evaluate a code submission against a problem.

        Pipeline:
        1. Check cache (unless skip_cache=True)
        2. Run static checks
        3. Execute code in sandbox
        4. Get LLM judge scores
        5. Compute overall score
        6. Cache and return

        Args:
            submission: Code submission
            problem: Problem definition
            skip_cache: If True, skip cache check and always re-evaluate

        Returns:
            EvaluationReport with execution results and judge scores
        """
        start_time = time.time()

        # Check cache
        if not skip_cache:
            cache_key = ResultCache.make_key(submission)
            cached = self.cache.get(cache_key)
            if cached:
                return cached

        # Static checks
        violations = self.static_analyzer.check(submission.code, submission.language)
        error_violations = [v for v in violations if v.severity == "error"]

        if error_violations:
            # Return error report for security violations
            error_msgs = "\n".join(v.message for v in error_violations)
            execution = ExecutionResult(
                status="runtime_error",
                tests_passed=0,
                tests_total=len(problem.tests),
                test_results=[],
                stderr=f"Security violations detected:\n{error_msgs}",
            )
            report = EvaluationReport(
                submission=submission,
                execution=execution,
                judge=None,
                overall_score=0.0,
                cost_usd=0.0,
                latency_ms=int((time.time() - start_time) * 1000),
            )
            # Cache even error results
            self.cache.store(ResultCache.make_key(submission), report)
            return report

        # Get function name from problem (if available via input_spec)
        # For now, use a reasonable default or extract from problem metadata
        function_name = self._get_function_name(submission.problem_id, submission.language)

        # Sandbox execution
        if submission.language == "python":
            from execution.runners.python import PythonRunner
            runner = PythonRunner()
            execution = runner.run(
                submission.code,
                problem.tests,
                working_dir=Path("/tmp"),
                timeout_sec=self.sandbox.config.sandbox_timeout_sec,
                function_name=function_name,
            )
        elif submission.language == "java":
            execution = self.sandbox.execute(
                submission.code,
                "java",
                problem.tests,
            )
        else:
            execution = ExecutionResult(
                status="runtime_error",
                tests_passed=0,
                tests_total=len(problem.tests),
                test_results=[],
                stderr=f"Unsupported language: {submission.language}",
            )

        # Get judge scores
        judge_scores = None
        try:
            judge_scores = await self.judge.judge(
                submission,
                execution,
                problem.statement,
                constraints=self._extract_constraints(problem.statement),
            )
        except Exception as e:
            # Continue without judge if it fails
            print(f"Judge error: {e}")

        # Compute overall score
        overall_score = self._compute_overall_score(execution, judge_scores)

        # Estimate cost (judge cost)
        cost_usd = self.judge.llm_client.get_cost_usd()

        # Build report
        report = EvaluationReport(
            submission=submission,
            execution=execution,
            judge=judge_scores,
            overall_score=overall_score,
            cost_usd=cost_usd,
            latency_ms=int((time.time() - start_time) * 1000),
        )

        # Cache result
        self.cache.store(ResultCache.make_key(submission), report)

        return report

    def _get_function_name(self, problem_id: str, language: str) -> str:
        """
        Get the function/method name for a problem and language.

        Args:
            problem_id: Problem identifier
            language: Programming language

        Returns:
            Function name (e.g., "twoSum", "solution")
        """
        try:
            from core.problems import get_input_spec
            spec = get_input_spec(problem_id)
            return spec.get("function_name", "solution")
        except Exception:
            return "solution"

    def _extract_constraints(self, problem_statement: str) -> str:
        """Extract constraints section from problem statement."""
        lines = problem_statement.split("\n")
        in_constraints = False
        constraints = []

        for line in lines:
            if "Constraints" in line or "constraint" in line.lower():
                in_constraints = True
                continue
            if in_constraints:
                if line.startswith("#"):
                    break
                if line.strip():
                    constraints.append(line.strip())

        return "\n".join(constraints[:5])  # Limit to first 5 constraint lines

    def _compute_overall_score(
        self, execution: ExecutionResult, judge_scores: dict | None
    ) -> float:
        """
        Compute overall score from execution and judge results.

        Weights:
        - 40% correctness (test pass rate)
        - 20% efficiency
        - 20% quality
        - 20% style

        Args:
            execution: Execution results
            judge_scores: Judge scores dict (criterion -> JudgeScore)

        Returns:
            Overall score (0.0 to 1.0)
        """
        # Correctness: normalize test pass rate
        correctness = execution.tests_passed / execution.tests_total if execution.tests_total > 0 else 0.0

        if not judge_scores:
            # If no judge scores, use only correctness
            return correctness

        # Normalize judge scores (1-5 scale to 0-1)
        def normalize_score(score: int) -> float:
            return (score - 1) / 4.0

        efficiency = normalize_score(judge_scores.get("efficiency", {}).score if "efficiency" in judge_scores else 3)
        quality = normalize_score(judge_scores.get("quality", {}).score if "quality" in judge_scores else 3)
        style = normalize_score(judge_scores.get("style", {}).score if "style" in judge_scores else 3)

        # Weighted average
        overall = 0.4 * correctness + 0.2 * efficiency + 0.2 * quality + 0.2 * style
        return min(1.0, max(0.0, overall))


# Conditional import to avoid circular dependency
from pathlib import Path
