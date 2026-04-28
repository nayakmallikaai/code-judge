"""Python code runner."""

import json
import subprocess
import sys
import time
from pathlib import Path
from typing import Any

from core.models import ExecutionResult, TestCase, TestResult
from execution.runners.base import Runner


class PythonRunner(Runner):
    """Runner for Python code."""

    def __init__(self):
        super().__init__("python")

    def compile(self, code: str, working_dir: Path) -> tuple[bool, str | None]:
        """
        Validate Python syntax.

        Args:
            code: Python source code
            working_dir: Working directory (not used for Python)

        Returns:
            Tuple of (success, error_message)
        """
        try:
            compile(code, "<string>", "exec")
            return True, None
        except SyntaxError as e:
            return False, f"SyntaxError: {e.msg} at line {e.lineno}"

    def run(
        self,
        code: str,
        test_cases: list[TestCase],
        working_dir: Path,
        timeout_sec: int,
        function_name: str = "solution",
    ) -> ExecutionResult:
        """
        Execute Python code against test cases.

        Args:
            code: Python source code (should define a function matching problem signature)
            test_cases: List of test cases to run
            working_dir: Directory to work in
            timeout_sec: Timeout per test in seconds
            function_name: Name of the function to call (default: "solution")

        Returns:
            ExecutionResult with test results
        """
        # Generate test harness
        harness_code = self._generate_harness(code, test_cases, function_name)
        harness_path = working_dir / "harness.py"

        try:
            harness_path.write_text(harness_code)
        except Exception as e:
            return ExecutionResult(
                status="runtime_error",
                tests_passed=0,
                tests_total=len(test_cases),
                test_results=[],
                stderr=f"Failed to write harness: {str(e)}",
            )

        # Execute harness
        start_time = time.time()
        try:
            result = subprocess.run(
                [sys.executable, str(harness_path)],
                cwd=working_dir,
                capture_output=True,
                text=True,
                timeout=timeout_sec * len(test_cases),
            )
            runtime_ms = (time.time() - start_time) * 1000

            stdout = result.stdout.strip()
            stderr = result.stderr.strip() if result.stderr else None

            if result.returncode != 0:
                return ExecutionResult(
                    status="runtime_error",
                    tests_passed=0,
                    tests_total=len(test_cases),
                    test_results=[],
                    stderr=stderr or f"Exit code {result.returncode}",
                    runtime_ms=runtime_ms,
                )

            # Parse JSON from last line of output
            return self._parse_results(stdout, stderr, runtime_ms, len(test_cases))

        except subprocess.TimeoutExpired:
            runtime_ms = (time.time() - start_time) * 1000
            return ExecutionResult(
                status="timeout",
                tests_passed=0,
                tests_total=len(test_cases),
                test_results=[],
                stderr="Execution timed out",
                runtime_ms=runtime_ms,
            )
        except Exception as e:
            runtime_ms = (time.time() - start_time) * 1000
            return ExecutionResult(
                status="runtime_error",
                tests_passed=0,
                tests_total=len(test_cases),
                test_results=[],
                stderr=str(e),
                runtime_ms=runtime_ms,
            )

    def _generate_harness(
        self, code: str, test_cases: list[TestCase], function_name: str = "solution"
    ) -> str:
        """Generate test harness that runs code against test cases."""
        test_json = json.dumps(
            [{"name": tc.name, "input": tc.input, "expected": tc.expected} for tc in test_cases]
        )

        harness = f'''import json
import sys

# User solution
{code}

# Test execution (parse JSON at runtime to handle true/false/null correctly)
test_data = json.loads({test_json!r})
results = []

for test in test_data:
    test_name = test["name"]
    test_input = test["input"]
    expected = test["expected"]

    try:
        # Call the solution function with unpacked input
        if isinstance(test_input, dict):
            actual = {function_name}(**test_input)
        elif isinstance(test_input, (list, tuple)):
            actual = {function_name}(*test_input)
        else:
            actual = {function_name}(test_input)

        passed = actual == expected
        results.append({{
            "test_name": test_name,
            "passed": passed,
            "expected": expected,
            "actual": actual,
            "error": None
        }})
    except Exception as e:
        results.append({{
            "test_name": test_name,
            "passed": False,
            "expected": expected,
            "actual": None,
            "error": str(e)
        }})

# Output JSON results on last line
print(json.dumps(results))
'''
        return harness

    def _parse_results(
        self, stdout: str, stderr: str | None, runtime_ms: float, total_tests: int
    ) -> ExecutionResult:
        """Parse JSON results from harness output."""
        lines = stdout.split("\n")
        json_line = lines[-1] if lines else ""

        try:
            results_data = json.loads(json_line)
            test_results = [TestResult(**r) for r in results_data]
            passed_count = sum(1 for r in test_results if r.passed)

            status = "passed" if passed_count == total_tests else "failed"
            return ExecutionResult(
                status=status,
                tests_passed=passed_count,
                tests_total=total_tests,
                test_results=test_results,
                runtime_ms=runtime_ms,
                stderr=stderr,
            )
        except (json.JSONDecodeError, ValueError) as e:
            return ExecutionResult(
                status="runtime_error",
                tests_passed=0,
                tests_total=total_tests,
                test_results=[],
                stderr=f"Failed to parse results: {str(e)}. Output: {stdout}",
                runtime_ms=runtime_ms,
            )
