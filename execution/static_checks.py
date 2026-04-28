"""Static analysis for code safety checks."""

import ast
from typing import Literal


class SecurityViolation:
    """A security violation found in code."""

    def __init__(self, severity: Literal["error", "warning"], message: str):
        self.severity = severity
        self.message = message

    def __repr__(self) -> str:
        return f"{self.severity.upper()}: {self.message}"


class StaticAnalyzer(ast.NodeVisitor):
    """AST-based static security analyzer."""

    DANGEROUS_MODULES = {
        "os",
        "subprocess",
        "sys",
        "importlib",
        "__builtin__",
        "builtins",
        "eval",
        "exec",
        "compile",
    }

    DANGEROUS_FUNCTIONS = {
        "exec",
        "eval",
        "__import__",
        "compile",
        "open",
        "file",
        "input",
        "raw_input",
    }

    def __init__(self):
        self.violations: list[SecurityViolation] = []

    def check(self, code: str, language: str = "python") -> list[SecurityViolation]:
        """
        Analyze code for security issues.

        Args:
            code: Source code to analyze
            language: Programming language

        Returns:
            List of SecurityViolation objects
        """
        if language == "python":
            return self._check_python(code)
        elif language == "java":
            return self._check_java(code)
        return []

    def _check_python(self, code: str) -> list[SecurityViolation]:
        """Check Python code for security issues."""
        self.violations = []
        try:
            tree = ast.parse(code)
            self.visit(tree)
        except SyntaxError:
            # Syntax errors are caught by compiler, not here
            pass
        return self.violations

    def _check_java(self, code: str) -> list[SecurityViolation]:
        """Check Java code for security issues."""
        violations = []

        # Check for dangerous imports
        dangerous_imports = [
            "Runtime",
            "ProcessBuilder",
            "System.exec",
            "java.lang.Runtime",
        ]

        for dangerous in dangerous_imports:
            if dangerous in code:
                violations.append(
                    SecurityViolation("error", f"Dangerous Java API detected: {dangerous}")
                )

        # Check for reflection
        if "java.lang.reflect" in code or "getDeclaredField" in code:
            violations.append(
                SecurityViolation("warning", "Java reflection detected")
            )

        return violations

    def visit_Import(self, node: ast.Import) -> None:
        """Check import statements."""
        for alias in node.names:
            module_name = alias.name.split(".")[0]
            if module_name in self.DANGEROUS_MODULES:
                self.violations.append(
                    SecurityViolation("error", f"Dangerous import detected: {module_name}")
                )
        self.generic_visit(node)

    def visit_ImportFrom(self, node: ast.ImportFrom) -> None:
        """Check from...import statements."""
        if node.module:
            module_name = node.module.split(".")[0]
            if module_name in self.DANGEROUS_MODULES:
                self.violations.append(
                    SecurityViolation(
                        "error", f"Dangerous import detected: from {node.module}"
                    )
                )
        self.generic_visit(node)

    def visit_Call(self, node: ast.Call) -> None:
        """Check function calls."""
        func_name = None

        if isinstance(node.func, ast.Name):
            func_name = node.func.id
        elif isinstance(node.func, ast.Attribute):
            func_name = node.func.attr

        if func_name in self.DANGEROUS_FUNCTIONS:
            self.violations.append(
                SecurityViolation("error", f"Dangerous function call detected: {func_name}()")
            )

        self.generic_visit(node)
