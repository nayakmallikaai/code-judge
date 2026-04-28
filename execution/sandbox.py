"""Docker-based sandbox for code execution."""

import json
import shutil
import tempfile
from pathlib import Path
from typing import Literal

import docker

from core.config import get_config
from core.models import ExecutionResult, TestCase
from execution.runners.python import PythonRunner
from execution.runners.java import JavaRunner


class Sandbox:
    """Isolated Docker-based code execution environment."""

    PYTHON_IMAGE = "python:3.11-slim"
    JAVA_IMAGE = "openjdk:21-slim"

    def __init__(self):
        """Initialize Docker client and config."""
        self.config = get_config()
        try:
            self.docker_client = docker.from_env()
        except Exception as e:
            raise RuntimeError(f"Failed to connect to Docker: {str(e)}")

    def execute(
        self,
        code: str,
        language: Literal["python", "java"],
        test_cases: list[TestCase],
    ) -> ExecutionResult:
        """
        Execute code in isolated Docker container.

        Args:
            code: Source code to execute
            language: Programming language
            test_cases: Test cases to run

        Returns:
            ExecutionResult with test results
        """
        # Create temporary working directory
        with tempfile.TemporaryDirectory() as tmpdir:
            working_dir = Path(tmpdir)

            # Get appropriate runner
            runner = PythonRunner() if language == "python" else JavaRunner()

            # First, compile locally to catch syntax errors before Docker
            success, compile_error = runner.compile(code, working_dir)
            if not success:
                return ExecutionResult(
                    status="compile_error",
                    tests_passed=0,
                    tests_total=len(test_cases),
                    test_results=[],
                    stderr=compile_error,
                )

            # Run in Docker
            image = self.PYTHON_IMAGE if language == "python" else self.JAVA_IMAGE
            return self._run_in_docker(code, language, test_cases, working_dir, image, runner)

    def _run_in_docker(
        self,
        code: str,
        language: str,
        test_cases: list[TestCase],
        working_dir: Path,
        image: str,
        runner,
    ) -> ExecutionResult:
        """
        Run code inside Docker container.

        Args:
            code: Source code
            language: Programming language
            test_cases: Test cases
            working_dir: Local working directory
            image: Docker image to use
            runner: Runner instance for execution

        Returns:
            ExecutionResult
        """
        container = None
        try:
            # Ensure image exists
            try:
                self.docker_client.images.get(image)
            except docker.errors.ImageNotFound:
                print(f"Pulling image {image}...")
                self.docker_client.images.pull(image)

            # Create container with strict isolation
            container = self.docker_client.containers.create(
                image,
                command="sleep 3600",
                detach=True,
                network_disabled=True,
                mem_limit=f"{self.config.sandbox_memory_mb}m",
                cpus=self.config.sandbox_cpus,
                read_only=self.config.sandbox_read_only,
                volumes={
                    str(working_dir): {
                        "bind": "/tmp/work",
                        "mode": "rw",
                    }
                },
                tmpfs={"/tmp": "size=100m,mode=1777"},
            )

            container.start()

            # Copy code into container
            code_path = working_dir / f"solution{runner.get_extension()}"
            code_path.write_text(code)

            # Run the execution inside container
            if language == "python":
                exec_result = self._run_python_in_container(
                    container, test_cases, working_dir
                )
            else:
                exec_result = self._run_java_in_container(container, code, test_cases, working_dir)

            return exec_result

        except docker.errors.DockerException as e:
            return ExecutionResult(
                status="runtime_error",
                tests_passed=0,
                tests_total=len(test_cases),
                test_results=[],
                stderr=f"Docker error: {str(e)}",
            )
        finally:
            # Clean up container
            if container and self.config.docker_remove_after_run:
                try:
                    container.stop(timeout=1)
                    container.remove(force=True)
                except Exception:
                    pass

    def _run_python_in_container(
        self, container, test_cases: list[TestCase], working_dir: Path
    ) -> ExecutionResult:
        """Run Python harness in container."""
        runner = PythonRunner()

        # Generate harness locally
        code_path = working_dir / "solution.py"
        code = code_path.read_text()
        harness_code = runner._generate_harness(code, test_cases)

        # Write harness
        harness_path = working_dir / "harness.py"
        harness_path.write_text(harness_code)

        # Execute harness in container
        timeout_sec = self.config.sandbox_timeout_sec * len(test_cases)
        try:
            exit_code, output = container.exec_run(
                ["python", "/tmp/work/harness.py"],
                timeout=timeout_sec,
            )

            stdout = output.decode("utf-8", errors="ignore").strip()
            if exit_code != 0:
                return ExecutionResult(
                    status="runtime_error",
                    tests_passed=0,
                    tests_total=len(test_cases),
                    test_results=[],
                    stderr=f"Exit code {exit_code}",
                )

            return runner._parse_results(stdout, None, 0, len(test_cases))

        except Exception as e:
            return ExecutionResult(
                status="timeout",
                tests_passed=0,
                tests_total=len(test_cases),
                test_results=[],
                stderr=str(e),
            )

    def _run_java_in_container(
        self, container, code: str, test_cases: list[TestCase], working_dir: Path
    ) -> ExecutionResult:
        """Run Java code in container."""
        runner = JavaRunner()

        # Write solution
        solution_path = working_dir / "Solution.java"
        solution_path.write_text(code)

        # Compile locally first to catch syntax errors
        success, compile_error = runner.compile(code, working_dir)
        if not success:
            return ExecutionResult(
                status="compile_error",
                tests_passed=0,
                tests_total=len(test_cases),
                test_results=[],
                stderr=compile_error,
            )

        # Generate harness
        harness_code = runner._generate_harness(test_cases)
        harness_path = working_dir / "TestHarness.java"
        harness_path.write_text(harness_code)

        # Compile harness in container
        try:
            exit_code, output = container.exec_run(
                ["javac", "/tmp/work/TestHarness.java"],
                timeout=10,
            )

            if exit_code != 0:
                return ExecutionResult(
                    status="runtime_error",
                    tests_passed=0,
                    tests_total=len(test_cases),
                    test_results=[],
                    stderr=output.decode("utf-8", errors="ignore"),
                )
        except Exception as e:
            return ExecutionResult(
                status="runtime_error",
                tests_passed=0,
                tests_total=len(test_cases),
                test_results=[],
                stderr=str(e),
            )

        # Run harness in container
        timeout_sec = self.config.sandbox_timeout_sec * len(test_cases)
        try:
            exit_code, output = container.exec_run(
                ["java", "-cp", "/tmp/work", "TestHarness"],
                timeout=timeout_sec,
            )

            if exit_code != 0:
                return ExecutionResult(
                    status="runtime_error",
                    tests_passed=0,
                    tests_total=len(test_cases),
                    test_results=[],
                    stderr=output.decode("utf-8", errors="ignore"),
                )

            stdout = output.decode("utf-8", errors="ignore").strip()
            return runner._parse_results(stdout, None, 0, len(test_cases))

        except Exception as e:
            return ExecutionResult(
                status="timeout",
                tests_passed=0,
                tests_total=len(test_cases),
                test_results=[],
                stderr=str(e),
            )
