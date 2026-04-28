"""Metrics and agreement analysis for evaluation results."""

from typing import Any

from core.models import EvaluationReport


def compute_agreement_metrics(reports: list[EvaluationReport]) -> dict[str, Any]:
    """
    Compute agreement metrics across multiple evaluations.

    Metrics include:
    - Per-criterion mean scores and variance
    - Pass rate consistency
    - Judge agreement patterns

    Args:
        reports: List of evaluation reports

    Returns:
        Dictionary with agreement metrics
    """
    if not reports:
        return {}

    # Collect scores by criterion
    scores_by_criterion = {
        "correctness_reasoning": [],
        "efficiency": [],
        "quality": [],
        "style": [],
    }

    for report in reports:
        if report.judge:
            for criterion, score_obj in report.judge.items():
                if criterion in scores_by_criterion:
                    scores_by_criterion[criterion].append(score_obj.score)

    # Compute statistics
    metrics = {
        "total_evaluations": len(reports),
        "by_criterion": {},
    }

    for criterion, scores in scores_by_criterion.items():
        if scores:
            mean = sum(scores) / len(scores)
            variance = sum((s - mean) ** 2 for s in scores) / len(scores) if len(scores) > 1 else 0
            metrics["by_criterion"][criterion] = {
                "mean": round(mean, 2),
                "variance": round(variance, 2),
                "min": min(scores),
                "max": max(scores),
                "count": len(scores),
            }

    # Overall score statistics
    overall_scores = [r.overall_score for r in reports]
    if overall_scores:
        mean_overall = sum(overall_scores) / len(overall_scores)
        variance_overall = (
            sum((s - mean_overall) ** 2 for s in overall_scores) / len(overall_scores)
            if len(overall_scores) > 1
            else 0
        )
        metrics["overall_score"] = {
            "mean": round(mean_overall, 3),
            "variance": round(variance_overall, 4),
            "min": round(min(overall_scores), 3),
            "max": round(max(overall_scores), 3),
        }

    # Test pass rate
    pass_counts = []
    total_counts = []
    for report in reports:
        if report.execution:
            pass_counts.append(report.execution.tests_passed)
            total_counts.append(report.execution.tests_total)

    if total_counts:
        pass_rate = sum(pass_counts) / sum(total_counts) if sum(total_counts) > 0 else 0
        metrics["pass_rate"] = round(pass_rate, 3)

    return metrics


def detect_verbosity_bias(reports: list[EvaluationReport]) -> dict[str, Any]:
    """
    Detect if longer code gets higher style/quality scores.

    Args:
        reports: List of evaluation reports

    Returns:
        Analysis of verbosity bias
    """
    code_lengths = []
    quality_scores = []
    style_scores = []

    for report in reports:
        code_lengths.append(len(report.submission.code))

        if report.judge:
            if "quality" in report.judge:
                quality_scores.append(report.judge["quality"].score)
            if "style" in report.judge:
                style_scores.append(report.judge["style"].score)

    result = {"has_bias": False, "correlation_quality": 0.0, "correlation_style": 0.0}

    if code_lengths and (quality_scores or style_scores):
        # Simple correlation: if longer code correlates with higher scores
        if quality_scores and len(quality_scores) == len(code_lengths):
            corr = _compute_correlation(code_lengths, quality_scores)
            result["correlation_quality"] = round(corr, 2)
            if abs(corr) > 0.5:
                result["has_bias"] = True

        if style_scores and len(style_scores) == len(code_lengths):
            corr = _compute_correlation(code_lengths, style_scores)
            result["correlation_style"] = round(corr, 2)
            if abs(corr) > 0.5:
                result["has_bias"] = True

    return result


def detect_position_bias(before_reports: list[EvaluationReport], after_reports: list[EvaluationReport]) -> dict[str, Any]:
    """
    Detect position bias by comparing scores when prompts are reordered.

    Args:
        before_reports: Evaluations with original prompt order
        after_reports: Evaluations with reversed prompt order

    Returns:
        Analysis of position bias
    """
    if not before_reports or not after_reports or len(before_reports) != len(after_reports):
        return {"error": "Reports list length mismatch"}

    score_diffs = {
        "correctness_reasoning": [],
        "efficiency": [],
        "quality": [],
        "style": [],
    }

    for before, after in zip(before_reports, after_reports):
        if before.judge and after.judge:
            for criterion in score_diffs:
                if criterion in before.judge and criterion in after.judge:
                    diff = after.judge[criterion].score - before.judge[criterion].score
                    score_diffs[criterion].append(diff)

    result = {
        "total_comparisons": len(before_reports),
        "by_criterion": {},
    }

    for criterion, diffs in score_diffs.items():
        if diffs:
            mean_diff = sum(diffs) / len(diffs)
            result["by_criterion"][criterion] = {
                "mean_difference": round(mean_diff, 2),
                "changes": len([d for d in diffs if d != 0]),
            }

    return result


def _compute_correlation(x: list[float], y: list[float]) -> float:
    """Compute Pearson correlation between two lists."""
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
