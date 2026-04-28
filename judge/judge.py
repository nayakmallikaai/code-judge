"""LLM-based multi-criterion code judge."""

import asyncio
import json
import time
from pathlib import Path
from typing import Literal

from core.models import ExecutionResult, JudgeScore, Submission
from judge.llm_client import LLMClient
from judge.rubrics import format_rubric_for_prompt, get_rubric


class Judge:
    """Multi-criterion code evaluator using LLM."""

    CRITERIA = ["correctness_reasoning", "efficiency", "quality", "style"]
    MAX_RETRIES = 2

    def __init__(self, llm_client: LLMClient, prompts_dir: Path = Path("judge/prompts")):
        """
        Initialize Judge.

        Args:
            llm_client: LLM client to use for scoring
            prompts_dir: Directory containing prompt templates
        """
        self.llm_client = llm_client
        self.prompts_dir = prompts_dir
        self.prompts = self._load_prompts()

    def _load_prompts(self) -> dict[str, str]:
        """Load prompt templates from files."""
        prompts = {}
        for criterion in self.CRITERIA:
            prompt_file = self.prompts_dir / f"{criterion}.txt"
            if prompt_file.exists():
                prompts[criterion] = prompt_file.read_text()
        return prompts

    async def judge(
        self,
        submission: Submission,
        execution: ExecutionResult,
        problem_statement: str,
        constraints: str = "",
    ) -> dict[str, JudgeScore] | None:
        """
        Evaluate submission across all criteria in parallel.

        Args:
            submission: Code submission
            execution: Execution results
            problem_statement: Problem description
            constraints: Problem constraints

        Returns:
            Dict mapping criterion name to JudgeScore, or None if judge unavailable
        """
        try:
            # Run all criteria evaluations in parallel
            tasks = [
                self._evaluate_criterion(
                    criterion,
                    submission,
                    execution,
                    problem_statement,
                    constraints,
                )
                for criterion in self.CRITERIA
            ]

            results = await asyncio.gather(*tasks, return_exceptions=True)

            # Collect results, filtering out exceptions
            scores = {}
            for criterion, result in zip(self.CRITERIA, results):
                if isinstance(result, Exception):
                    # Log but continue with other criteria
                    print(f"Error evaluating {criterion}: {result}")
                    continue
                if result is not None:
                    scores[criterion] = result

            return scores if scores else None

        except Exception as e:
            print(f"Judge error: {e}")
            return None

    async def _evaluate_criterion(
        self,
        criterion: str,
        submission: Submission,
        execution: ExecutionResult,
        problem_statement: str,
        constraints: str,
    ) -> JudgeScore | None:
        """
        Evaluate a single criterion.

        Args:
            criterion: Criterion name
            submission: Code submission
            execution: Execution results
            problem_statement: Problem description
            constraints: Problem constraints

        Returns:
            JudgeScore or None if evaluation failed
        """
        prompt = self._build_prompt(
            criterion, submission, execution, problem_statement, constraints
        )

        # Retry logic for JSON parsing
        for attempt in range(self.MAX_RETRIES + 1):
            try:
                response = self.llm_client.complete(prompt, temperature=0.3)

                # Parse JSON response
                score_data = json.loads(response)

                # Validate structure
                if not all(
                    k in score_data for k in ["criterion", "score", "reasoning", "confidence"]
                ):
                    raise ValueError(f"Missing required fields in response: {score_data}")

                # Validate score range
                if not 1 <= score_data["score"] <= 5:
                    raise ValueError(f"Score out of range: {score_data['score']}")

                # Validate confidence range
                if not 0.0 <= score_data["confidence"] <= 1.0:
                    raise ValueError(f"Confidence out of range: {score_data['confidence']}")

                return JudgeScore(**score_data)

            except json.JSONDecodeError as e:
                if attempt < self.MAX_RETRIES:
                    # Retry with correction instruction
                    retry_prompt = (
                        prompt
                        + f"\n\nYour previous response was not valid JSON: {str(e)}.\n"
                        + "Please correct it and respond with ONLY valid JSON."
                    )
                    prompt = retry_prompt
                else:
                    print(f"Failed to parse JSON for {criterion} after {self.MAX_RETRIES} retries")
                    return None

            except (ValueError, TypeError) as e:
                if attempt < self.MAX_RETRIES:
                    retry_prompt = (
                        prompt
                        + f"\n\nYour previous response had validation errors: {str(e)}.\n"
                        + "Please respond with valid JSON following the exact format specified."
                    )
                    prompt = retry_prompt
                else:
                    print(f"Invalid response structure for {criterion}: {e}")
                    return None

        return None

    def _build_prompt(
        self,
        criterion: str,
        submission: Submission,
        execution: ExecutionResult,
        problem_statement: str,
        constraints: str,
    ) -> str:
        """Build prompt for a criterion."""
        template = self.prompts.get(criterion, "")
        if not template:
            return ""

        # Format test results
        test_results_text = self._format_test_results(execution)

        # Get rubric for this criterion
        rubric = format_rubric_for_prompt(criterion)

        # Build prompt with all variables
        prompt = template.format(
            problem_statement=problem_statement,
            solution_code=submission.code,
            language=submission.language,
            test_results=test_results_text,
            constraints=constraints or "Not specified",
            rubric=rubric,
        )

        return prompt

    @staticmethod
    def _format_test_results(execution: ExecutionResult) -> str:
        """Format execution results as readable text."""
        lines = [
            f"Status: {execution.status}",
            f"Tests Passed: {execution.tests_passed}/{execution.tests_total}",
        ]

        if execution.runtime_ms is not None:
            lines.append(f"Runtime: {execution.runtime_ms:.2f}ms")

        if execution.stderr:
            lines.append(f"Errors: {execution.stderr}")

        if execution.test_results:
            lines.append("\nTest Results:")
            for tr in execution.test_results[:5]:  # Show first 5 tests
                status = "✓ PASS" if tr.passed else "✗ FAIL"
                lines.append(f"  {status}: {tr.test_name}")
                if not tr.passed:
                    lines.append(f"    Expected: {tr.expected}")
                    lines.append(f"    Actual: {tr.actual}")
                    if tr.error:
                        lines.append(f"    Error: {tr.error}")

            if len(execution.test_results) > 5:
                lines.append(f"  ... and {len(execution.test_results) - 5} more tests")

        return "\n".join(lines)
