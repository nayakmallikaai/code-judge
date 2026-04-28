"""Batch evaluation and analysis tools."""

import asyncio
from typing import Any

from core.models import EvaluationReport, Submission, Problem
from core.orchestrator import Orchestrator
from core.problems import load_problem
from evaluation.metrics import compute_agreement_metrics


class BatchEvaluator:
    """Evaluate multiple submissions in batch and generate analysis."""

    def __init__(self, orchestrator: Orchestrator):
        """
        Initialize batch evaluator.

        Args:
            orchestrator: Orchestrator instance for evaluation
        """
        self.orchestrator = orchestrator

    async def evaluate_batch(
        self,
        submissions: list[dict],
        skip_cache: bool = False,
    ) -> list[EvaluationReport]:
        """
        Evaluate multiple submissions.

        Args:
            submissions: List of submission dicts with problem_id, language, code, source
            skip_cache: If True, skip cache and re-evaluate everything

        Returns:
            List of evaluation reports
        """
        results = []

        for submission_dict in submissions:
            try:
                problem_id = submission_dict.get("problem_id")
                if not problem_id:
                    continue

                problem = load_problem(problem_id)
                submission = Submission(**{
                    "problem_id": problem_id,
                    "language": submission_dict.get("language", "python"),
                    "code": submission_dict.get("code", ""),
                    "source": submission_dict.get("source", "unknown"),
                })

                report = await self.orchestrator.evaluate(submission, problem, skip_cache=skip_cache)
                results.append(report)

            except Exception as e:
                print(f"Error evaluating submission: {e}")
                continue

        return results

    def summarize_batch(self, reports: list[EvaluationReport]) -> dict[str, Any]:
        """
        Generate summary statistics for batch evaluation.

        Args:
            reports: List of evaluation reports

        Returns:
            Summary dictionary with statistics
        """
        if not reports:
            return {"error": "No reports to summarize"}

        # Metrics
        metrics = compute_agreement_metrics(reports)

        # Per-source breakdown
        by_source = {}
        for report in reports:
            source = report.submission.source
            if source not in by_source:
                by_source[source] = {
                    "count": 0,
                    "avg_score": 0.0,
                    "pass_rate": 0.0,
                    "scores": [],
                }

            by_source[source]["count"] += 1
            by_source[source]["scores"].append(report.overall_score)

            if report.execution:
                by_source[source]["pass_rate"] += (
                    report.execution.tests_passed / report.execution.tests_total
                    if report.execution.tests_total > 0
                    else 0
                )

        # Compute averages
        for source, data in by_source.items():
            if data["scores"]:
                data["avg_score"] = sum(data["scores"]) / len(data["scores"])
            if data["count"] > 0:
                data["pass_rate"] /= data["count"]

        # Language breakdown
        by_language = {}
        for report in reports:
            lang = report.submission.language
            if lang not in by_language:
                by_language[lang] = {
                    "count": 0,
                    "avg_score": 0.0,
                    "scores": [],
                }

            by_language[lang]["count"] += 1
            by_language[lang]["scores"].append(report.overall_score)

        for lang, data in by_language.items():
            if data["scores"]:
                data["avg_score"] = sum(data["scores"]) / len(data["scores"])

        return {
            "total_evaluations": len(reports),
            "metrics": metrics,
            "by_source": by_source,
            "by_language": by_language,
        }

    async def compare_implementations(
        self,
        problem_id: str,
        implementations: dict[str, str],  # {source: code}
    ) -> dict[str, Any]:
        """
        Compare multiple implementations of the same problem.

        Args:
            problem_id: Problem ID
            implementations: Dict mapping source name to code

        Returns:
            Comparison report
        """
        try:
            problem = load_problem(problem_id)
        except Exception as e:
            return {"error": f"Problem not found: {e}"}

        # Evaluate each implementation
        results = {}
        for source, code in implementations.items():
            submission = Submission(
                problem_id=problem_id,
                language="python",  # Default to Python
                code=code,
                source=source,
            )

            try:
                report = await self.orchestrator.evaluate(submission, problem)
                results[source] = {
                    "report": report,
                    "overall_score": report.overall_score,
                    "test_pass_rate": (
                        report.execution.tests_passed / report.execution.tests_total
                        if report.execution.tests_total > 0
                        else 0
                    ),
                }
            except Exception as e:
                results[source] = {"error": str(e)}

        return {
            "problem_id": problem_id,
            "implementations": results,
            "best": max(
                (k, v) for k, v in results.items() if "error" not in v
            )[0] if results else None,
        }
