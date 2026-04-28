"""Structured rubrics for code evaluation."""

from typing import TypedDict


class RubricLevel(TypedDict):
    """A level in a rubric scale."""

    score: int
    description: str


# Correctness Reasoning Rubric
CORRECTNESS_RUBRIC = {
    1: "Solution does not compile or completely fails all test cases. Fundamental misunderstanding of the problem.",
    2: "Solution compiles but fails most test cases. Major logic errors or incomplete understanding of requirements.",
    3: "Solution passes 50-80% of test cases. Some logic errors or edge case handling issues.",
    4: "Solution passes 80-95% of test cases. Minor bugs or edge cases not fully handled.",
    5: "Solution compiles and passes all test cases correctly.",
}

# Efficiency Rubric
EFFICIENCY_RUBRIC = {
    1: "Algorithm is brute force or has exponential time complexity. Inefficient for the problem constraints.",
    2: "Time complexity is O(n²) or worse for problems that admit O(n) or O(n log n) solutions.",
    3: "Algorithm is acceptable but not optimal. Time complexity is O(n log n) when O(n) is achievable, or uses excessive memory.",
    4: "Algorithm is efficient with good time and space complexity. Minor optimizations possible.",
    5: "Algorithm is highly optimized for the problem constraints. Optimal or near-optimal time and space complexity.",
}

# Code Quality Rubric
QUALITY_RUBRIC = {
    1: "Code is poorly organized, hard to follow, with no meaningful variable names or structure.",
    2: "Code is somewhat readable but has inconsistent style, unclear logic flow, or poor separation of concerns.",
    3: "Code is reasonably readable and organized. Variable names are mostly clear; logic flow is understandable.",
    4: "Code is well-organized and readable. Clear variable names, good function/method structure, and logical flow.",
    5: "Code is exceptionally well-written. Clear intent, excellent naming conventions, well-structured, follows best practices.",
}

# Style Rubric
STYLE_RUBRIC = {
    1: "Violates language conventions. Inconsistent naming, formatting, or idioms.",
    2: "Some style issues. Inconsistent indentation, naming conventions, or language idioms.",
    3: "Mostly follows language conventions. Minor style inconsistencies.",
    4: "Adheres to language conventions and style guidelines. Idiomatic code.",
    5: "Excellent adherence to language-specific conventions, idioms, and style. Could serve as a reference.",
}


def get_rubric(criterion: str) -> dict[int, str]:
    """
    Get the rubric for a criterion.

    Args:
        criterion: One of "correctness_reasoning", "efficiency", "quality", "style"

    Returns:
        Dictionary mapping score (1-5) to description
    """
    rubrics = {
        "correctness_reasoning": CORRECTNESS_RUBRIC,
        "efficiency": EFFICIENCY_RUBRIC,
        "quality": QUALITY_RUBRIC,
        "style": STYLE_RUBRIC,
    }
    return rubrics.get(criterion, {})


def format_rubric_for_prompt(criterion: str) -> str:
    """
    Format a rubric as a string for inclusion in prompts.

    Args:
        criterion: Criterion name

    Returns:
        Formatted rubric string
    """
    rubric = get_rubric(criterion)
    lines = [f"{criterion.upper().replace('_', ' ')} RUBRIC:\n"]
    for score, desc in sorted(rubric.items()):
        lines.append(f"{score}: {desc}")
    return "\n".join(lines)
