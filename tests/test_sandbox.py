"""Tests for sandbox execution."""

import json
import tempfile
from pathlib import Path

import pytest

from core.models import TestCase
from execution.runners.python import PythonRunner
from execution.static_checks import StaticAnalyzer


class TestPythonRunner:
    """Test Python code execution."""

    @pytest.fixture
    def runner(self) -> PythonRunner:
        return PythonRunner()

    @pytest.fixture
    def test_cases(self) -> list[TestCase]:
        """Two Sum test cases."""
        return [
            TestCase(name="basic", input={"nums": [2, 7, 11, 15], "target": 9}, expected=[0, 1]),
            TestCase(name="example2", input={"nums": [3, 2, 4], "target": 6}, expected=[1, 2]),
        ]

    def test_compile_valid_code(self, runner: PythonRunner) -> None:
        """Test compilation of valid Python code."""
        code = "def twoSum(nums, target): return [0, 1]"
        success, error = runner.compile(code, Path("/tmp"))
        assert success
        assert error is None

    def test_compile_invalid_code(self, runner: PythonRunner) -> None:
        """Test compilation of invalid Python code."""
        code = "def twoSum(nums, target\n  return [0, 1]"
        success, error = runner.compile(code, Path("/tmp"))
        assert not success
        assert error is not None
        assert "SyntaxError" in error

    def test_passing_solution(self, runner: PythonRunner, test_cases: list[TestCase]) -> None:
        """Test correct solution passes all tests."""
        code = """
def twoSum(nums, target):
    seen = {}
    for i, num in enumerate(nums):
        complement = target - num
        if complement in seen:
            return [seen[complement], i]
        seen[num] = i
    return []
"""
        with tempfile.TemporaryDirectory() as tmpdir:
            result = runner.run(code, test_cases, Path(tmpdir), timeout_sec=5, function_name="twoSum")

        assert result.status == "passed"
        assert result.tests_passed == len(test_cases)
        assert len(result.test_results) == len(test_cases)
        assert all(tr.passed for tr in result.test_results)

    def test_failing_solution(self, runner: PythonRunner, test_cases: list[TestCase]) -> None:
        """Test buggy solution fails."""
        code = """
def twoSum(nums, target):
    # Buggy: always returns [0, 1]
    return [0, 1]
"""
        with tempfile.TemporaryDirectory() as tmpdir:
            result = runner.run(code, test_cases, Path(tmpdir), timeout_sec=5, function_name="twoSum")

        assert result.status == "failed"
        assert result.tests_passed < len(test_cases)
        # Second test case expects [1, 2], should fail
        assert not result.test_results[1].passed

    def test_runtime_error(self, runner: PythonRunner, test_cases: list[TestCase]) -> None:
        """Test solution with runtime error during execution."""
        code = """
def twoSum(nums, target):
    x = 1 / 0  # ZeroDivisionError
    return []
"""
        with tempfile.TemporaryDirectory() as tmpdir:
            result = runner.run(code, test_cases, Path(tmpdir), timeout_sec=5, function_name="twoSum")

        # When code raises an exception during test execution, all tests fail
        assert result.status == "failed"
        assert result.tests_passed == 0
        assert all(not tr.passed for tr in result.test_results)
        assert all(tr.error is not None for tr in result.test_results)

    def test_timeout(self, runner: PythonRunner, test_cases: list[TestCase]) -> None:
        """Test infinite loop times out."""
        code = """
def twoSum(nums, target):
    while True:
        pass  # Infinite loop
"""
        with tempfile.TemporaryDirectory() as tmpdir:
            result = runner.run(code, test_cases, Path(tmpdir), timeout_sec=1, function_name="twoSum")

        assert result.status == "timeout"

    def test_multiple_solutions(self, runner: PythonRunner) -> None:
        """Test solution that returns correct result in different order."""
        code = """
def twoSum(nums, target):
    seen = {}
    for i, num in enumerate(nums):
        complement = target - num
        if complement in seen:
            return [seen[complement], i]
        seen[num] = i
    return []
"""
        test_cases = [
            TestCase(
                name="unordered_indices",
                input={"nums": [2, 7, 11, 15], "target": 9},
                expected=[0, 1],
            ),
        ]

        with tempfile.TemporaryDirectory() as tmpdir:
            result = runner.run(code, test_cases, Path(tmpdir), timeout_sec=5, function_name="twoSum")

        assert result.status == "passed"
        assert result.test_results[0].passed


class TestStaticAnalyzer:
    """Test static code analysis."""

    @pytest.fixture
    def analyzer(self) -> StaticAnalyzer:
        return StaticAnalyzer()

    def test_safe_code(self, analyzer: StaticAnalyzer) -> None:
        """Test safe code passes analysis."""
        code = """
def twoSum(nums, target):
    seen = {}
    for i, num in enumerate(nums):
        if target - num in seen:
            return [seen[target - num], i]
        seen[num] = i
    return []
"""
        violations = analyzer.check(code, "python")
        assert len(violations) == 0

    def test_dangerous_import_os(self, analyzer: StaticAnalyzer) -> None:
        """Test detection of os import."""
        code = """
import os
def twoSum(nums, target):
    os.system('rm -rf /')
    return []
"""
        violations = analyzer.check(code, "python")
        assert len(violations) > 0
        assert any("os" in v.message for v in violations)
        assert any(v.severity == "error" for v in violations)

    def test_dangerous_import_subprocess(self, analyzer: StaticAnalyzer) -> None:
        """Test detection of subprocess import."""
        code = """
import subprocess
def twoSum(nums, target):
    subprocess.run(['rm', '-rf', '/'])
    return []
"""
        violations = analyzer.check(code, "python")
        assert len(violations) > 0
        assert any("subprocess" in v.message for v in violations)

    def test_dangerous_eval(self, analyzer: StaticAnalyzer) -> None:
        """Test detection of eval call."""
        code = """
def twoSum(nums, target):
    eval("__import__('os').system('rm -rf /')")
    return []
"""
        violations = analyzer.check(code, "python")
        assert len(violations) > 0
        assert any("eval" in v.message for v in violations)

    def test_dangerous_exec(self, analyzer: StaticAnalyzer) -> None:
        """Test detection of exec call."""
        code = """
def twoSum(nums, target):
    exec("import os")
    return []
"""
        violations = analyzer.check(code, "python")
        assert len(violations) > 0
        assert any("exec" in v.message for v in violations)

    def test_java_dangerous_runtime(self, analyzer: StaticAnalyzer) -> None:
        """Test detection of Runtime in Java."""
        code = """
public class Solution {
    public int[] twoSum(int[] nums, int target) {
        Runtime.getRuntime().exec("rm -rf /");
        return new int[]{};
    }
}
"""
        violations = analyzer.check(code, "java")
        assert len(violations) > 0
        assert any("Runtime" in v.message for v in violations)

    def test_java_reflection(self, analyzer: StaticAnalyzer) -> None:
        """Test detection of reflection in Java."""
        code = """
public class Solution {
    public int[] twoSum(int[] nums, int target) {
        Class<?> c = Solution.class;
        c.getDeclaredField("secret");
        return new int[]{};
    }
}
"""
        violations = analyzer.check(code, "java")
        assert len(violations) > 0
        assert any("reflection" in v.message.lower() for v in violations)


class TestIntegration:
    """Integration tests for end-to-end execution."""

    def test_two_sum_end_to_end(self) -> None:
        """Test Two Sum solution end-to-end."""
        runner = PythonRunner()
        code = """
def twoSum(nums, target):
    seen = {}
    for i, num in enumerate(nums):
        complement = target - num
        if complement in seen:
            return [seen[complement], i]
        seen[num] = i
    return []
"""

        test_cases = [
            TestCase(name="ex1", input={"nums": [2, 7, 11, 15], "target": 9}, expected=[0, 1]),
            TestCase(name="ex2", input={"nums": [3, 2, 4], "target": 6}, expected=[1, 2]),
            TestCase(name="ex3", input={"nums": [3, 3], "target": 6}, expected=[0, 1]),
            TestCase(name="neg", input={"nums": [-1, -2, -3, 5, 10], "target": 8}, expected=[1, 4]),
        ]

        # Compile
        success, error = runner.compile(code, Path("/tmp"))
        assert success

        # Static check
        analyzer = StaticAnalyzer()
        violations = analyzer.check(code, "python")
        assert len(violations) == 0

        # Run
        with tempfile.TemporaryDirectory() as tmpdir:
            result = runner.run(code, test_cases, Path(tmpdir), timeout_sec=5, function_name="twoSum")

        assert result.status == "passed"
        assert result.tests_passed == len(test_cases)
        assert result.runtime_ms is not None
        assert result.runtime_ms > 0
