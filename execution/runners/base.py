"""Abstract base class for code runners."""

from abc import ABC, abstractmethod
from pathlib import Path
from core.models import ExecutionResult, TestCase


class Runner(ABC):
    """Abstract base class for language-specific code execution."""

    def __init__(self, language: str):
        """
        Initialize runner.

        Args:
            language: Language identifier (e.g., "python", "java")
        """
        self.language = language

    @abstractmethod
    def compile(self, code: str, working_dir: Path) -> tuple[bool, str | None]:
        """
        Compile or validate code.

        Args:
            code: Source code to compile
            working_dir: Directory to work in

        Returns:
            Tuple of (success: bool, error_message: str | None)
        """
        pass

    @abstractmethod
    def run(
        self, code: str, test_cases: list[TestCase], working_dir: Path, timeout_sec: int
    ) -> ExecutionResult:
        """
        Execute code against test cases.

        Args:
            code: Source code to execute
            test_cases: List of test cases to run
            working_dir: Directory to work in
            timeout_sec: Timeout per test in seconds

        Returns:
            ExecutionResult with status, test results, and metadata
        """
        pass

    def get_extension(self) -> str:
        """Get file extension for this language."""
        extensions = {"python": ".py", "java": ".java"}
        return extensions.get(self.language, "")

    def get_main_class_name(self) -> str:
        """Get main class name (for languages that need it)."""
        return "Solution"
