"""Problem loading and management."""

import json
from pathlib import Path
from typing import Any

from core.models import Problem, TestCase


def load_problem(problem_id: str) -> Problem:
    """
    Load a problem by ID from the problems directory.

    Args:
        problem_id: Problem identifier (directory name)

    Returns:
        Problem object with all metadata and test cases

    Raises:
        ValueError: If problem directory or required files don't exist
    """
    problem_dir = Path(__file__).parent.parent / "problems" / problem_id

    if not problem_dir.exists():
        raise ValueError(f"Problem directory not found: {problem_dir}")

    # Load problem statement
    problem_md = problem_dir / "problem.md"
    if not problem_md.exists():
        raise ValueError(f"Problem statement not found: {problem_md}")
    statement = problem_md.read_text()

    # Load test cases
    tests_json = problem_dir / "tests.json"
    if not tests_json.exists():
        raise ValueError(f"Test cases not found: {tests_json}")
    tests_data = json.loads(tests_json.read_text())
    test_cases = [
        TestCase(
            name=t["name"],
            input=t["input"],
            expected=t["expected"],
            timeout_ms=t.get("timeout_ms", 5000),
        )
        for t in tests_data
    ]

    # Load reference solutions
    reference_dir = problem_dir / "reference"
    reference_solutions = {}
    if reference_dir.exists():
        for lang_file in reference_dir.glob("solution.*"):
            lang = lang_file.suffix.lstrip(".")
            if lang in ("py", "java"):
                reference_solutions[lang] = lang_file.read_text()

    # Extract difficulty from problem.md
    difficulty = _extract_difficulty_from_md(statement)

    return Problem(
        id=problem_id,
        title=_extract_title_from_md(statement),
        difficulty=difficulty,
        statement=statement,
        tests=test_cases,
        reference_solutions=reference_solutions,
    )


def get_input_spec(problem_id: str) -> dict[str, Any]:
    """
    Load input specification for a problem.

    Args:
        problem_id: Problem identifier

    Returns:
        Dictionary with function_name, params, return_type, compare_mode

    Raises:
        ValueError: If input_spec.json doesn't exist
    """
    spec_file = Path(__file__).parent.parent / "problems" / problem_id / "input_spec.json"

    if not spec_file.exists():
        raise ValueError(f"Input specification not found: {spec_file}")

    return json.loads(spec_file.read_text())


def list_problems() -> list[Problem]:
    """
    List all available problems.

    Returns:
        List of Problem objects for all problems in the problems directory
    """
    problems_dir = Path(__file__).parent.parent / "problems"
    problems = []

    for problem_dir in sorted(problems_dir.iterdir()):
        if problem_dir.is_dir() and not problem_dir.name.startswith("."):
            try:
                problems.append(load_problem(problem_dir.name))
            except ValueError:
                # Skip problems with missing files
                pass

    return problems


def _extract_title_from_md(md_content: str) -> str:
    """Extract problem title from markdown content."""
    for line in md_content.split("\n"):
        if line.startswith("# "):
            return line[2:].strip()
    return "Untitled"


def _extract_difficulty_from_md(md_content: str) -> str:
    """Extract difficulty level from markdown content."""
    lines = md_content.split("\n")
    for i, line in enumerate(lines):
        if "Difficulty" in line:
            # Check current line and next line
            content = line
            if i + 1 < len(lines):
                content += " " + lines[i + 1]

            if "easy" in content.lower():
                return "easy"
            if "medium" in content.lower():
                return "medium"
            if "hard" in content.lower():
                return "hard"
    # Default if not found
    return "medium"
