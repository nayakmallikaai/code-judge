"""Java code runner."""

import json
import subprocess
import time
from pathlib import Path

from core.models import ExecutionResult, TestCase, TestResult
from execution.runners.base import Runner


class JavaRunner(Runner):
    """Runner for Java code."""

    def __init__(self):
        super().__init__("java")

    def compile(self, code: str, working_dir: Path) -> tuple[bool, str | None]:
        """
        Compile Java code.

        Args:
            code: Java source code
            working_dir: Directory to work in

        Returns:
            Tuple of (success, error_message)
        """
        solution_file = working_dir / "Solution.java"

        try:
            solution_file.write_text(code)
        except Exception as e:
            return False, f"Failed to write file: {str(e)}"

        try:
            result = subprocess.run(
                ["javac", str(solution_file)],
                cwd=working_dir,
                capture_output=True,
                text=True,
                timeout=10,
            )

            if result.returncode != 0:
                error = result.stderr or result.stdout or "Unknown compilation error"
                return False, error

            return True, None

        except FileNotFoundError:
            return False, "javac not found on system"
        except subprocess.TimeoutExpired:
            return False, "Compilation timed out"
        except Exception as e:
            return False, f"Compilation error: {str(e)}"

    def run(
        self, code: str, test_cases: list[TestCase], working_dir: Path, timeout_sec: int
    ) -> ExecutionResult:
        """
        Execute Java code against test cases.

        Args:
            code: Java source code (should define Solution class with solution method)
            test_cases: List of test cases to run
            working_dir: Directory to work in
            timeout_sec: Timeout per test in seconds

        Returns:
            ExecutionResult with test results
        """
        # First compile
        success, error = self.compile(code, working_dir)
        if not success:
            return ExecutionResult(
                status="compile_error",
                tests_passed=0,
                tests_total=len(test_cases),
                test_results=[],
                stderr=error,
            )

        # Generate and run test harness
        harness_code = self._generate_harness(test_cases)
        harness_file = working_dir / "TestHarness.java"

        try:
            harness_file.write_text(harness_code)
        except Exception as e:
            return ExecutionResult(
                status="runtime_error",
                tests_passed=0,
                tests_total=len(test_cases),
                test_results=[],
                stderr=f"Failed to write test harness: {str(e)}",
            )

        # Compile harness
        try:
            result = subprocess.run(
                ["javac", str(harness_file)],
                cwd=working_dir,
                capture_output=True,
                text=True,
                timeout=10,
            )
            if result.returncode != 0:
                return ExecutionResult(
                    status="runtime_error",
                    tests_passed=0,
                    tests_total=len(test_cases),
                    test_results=[],
                    stderr=f"Test harness compilation failed: {result.stderr or result.stdout}",
                )
        except Exception as e:
            return ExecutionResult(
                status="runtime_error",
                tests_passed=0,
                tests_total=len(test_cases),
                test_results=[],
                stderr=f"Failed to compile harness: {str(e)}",
            )

        # Run harness
        start_time = time.time()
        try:
            result = subprocess.run(
                ["java", "-cp", str(working_dir), "TestHarness"],
                cwd=working_dir,
                capture_output=True,
                text=True,
                timeout=timeout_sec * len(test_cases),
            )
            runtime_ms = (time.time() - start_time) * 1000

            if result.returncode != 0:
                return ExecutionResult(
                    status="runtime_error",
                    tests_passed=0,
                    tests_total=len(test_cases),
                    test_results=[],
                    stderr=result.stderr or f"Exit code {result.returncode}",
                    runtime_ms=runtime_ms,
                )

            # Parse JSON from last line
            return self._parse_results(result.stdout, result.stderr, runtime_ms, len(test_cases))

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

    def _generate_harness(self, test_cases: list[TestCase]) -> str:
        """
        Generate Java test harness without external dependencies.

        Embeds test data as Java literals and builds JSON output manually.
        """
        # Generate test execution code
        test_blocks = []
        for tc in test_cases:
            test_name = tc.name
            # Extract Two Sum specific input
            nums = tc.input.get("nums", [])
            target = tc.input.get("target", 0)
            expected = tc.expected

            # Generate Java array literals for nums and expected
            nums_array = "{" + ", ".join(str(n) for n in nums) + "}"
            expected_array = "{" + ", ".join(str(e) for e in expected) + "}"

            test_block = f'''        // Test: {test_name}
        {{
            int[] nums = new int[] {nums_array};
            int target = {target};
            int[] expected = new int[] {expected_array};

            try {{
                int[] actual = solution.twoSum(nums, target);
                boolean passed = arraysEqual(actual, expected);

                sb.append(String.format(
                    "{{\\"test_name\\":\\"%s\\",\\"passed\\":%b,\\"expected\\":%s,\\"actual\\":%s,\\"error\\":null}}",
                    "{test_name}", passed, intArrayToJson(expected), intArrayToJson(actual)
                ));
                if (testIndex < {len(test_cases) - 1}) sb.append(",");
                testIndex++;
            }} catch (Exception e) {{
                sb.append(String.format(
                    "{{\\"test_name\\":\\"%s\\",\\"passed\\":false,\\"expected\\":%s,\\"actual\\":null,\\"error\\":\\"%s\\"}}",
                    "{test_name}", intArrayToJson(new int[] {expected_array}), escapeJson(e.getMessage())
                ));
                if (testIndex < {len(test_cases) - 1}) sb.append(",");
                testIndex++;
            }}
        }}
'''
            test_blocks.append(test_block)

        tests_code = "\n".join(test_blocks)

        harness = f'''import java.util.*;

public class TestHarness {{
    public static void main(String[] args) {{
        StringBuilder sb = new StringBuilder("[");
        int testIndex = 0;
        Solution solution = new Solution();

{tests_code}

        sb.append("]");
        System.out.println(sb.toString());
    }}

    private static String intArrayToJson(int[] arr) {{
        if (arr == null) return "null";
        StringBuilder sb = new StringBuilder("[");
        for (int i = 0; i < arr.length; i++) {{
            sb.append(arr[i]);
            if (i < arr.length - 1) sb.append(",");
        }}
        sb.append("]");
        return sb.toString();
    }}

    private static String escapeJson(String s) {{
        if (s == null) return "";
        return s.replace("\\\\", "\\\\\\\\").replace("\\"", "\\\\\\"").replace("\\n", "\\\\n");
    }}

    private static boolean arraysEqual(int[] a, int[] b) {{
        if (a == null && b == null) return true;
        if (a == null || b == null) return false;
        if (a.length != b.length) return false;
        for (int i = 0; i < a.length; i++) {{
            if (a[i] != b[i]) return false;
        }}
        return true;
    }}
}}
'''
        return harness

    def _parse_results(
        self, stdout: str, stderr: str | None, runtime_ms: float, total_tests: int
    ) -> ExecutionResult:
        """Parse JSON results from harness output."""
        lines = stdout.strip().split("\n")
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
