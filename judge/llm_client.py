"""LLM client abstraction and implementations."""

import json
from abc import ABC, abstractmethod
from typing import Any

from anthropic import Anthropic


class LLMClient(ABC):
    """Abstract base class for LLM providers."""

    @abstractmethod
    def complete(self, prompt: str, temperature: float = 0.3) -> str:
        """
        Get a completion from the LLM.

        Args:
            prompt: The prompt to send
            temperature: Sampling temperature (0-1)

        Returns:
            The completion text
        """
        pass

    @abstractmethod
    def get_cost_usd(self) -> float:
        """Get the total cost in USD for all API calls made so far."""
        pass


class AnthropicLLMClient(LLMClient):
    """Anthropic Claude API client for code evaluation."""

    def __init__(self, api_key: str, model: str = "claude-haiku-4-5-20251001"):
        """
        Initialize Anthropic client.

        Args:
            api_key: Anthropic API key
            model: Model to use (default: claude-haiku-4-5-20251001)
        """
        self.client = Anthropic(api_key=api_key)
        self.model = model
        self.total_input_tokens = 0
        self.total_output_tokens = 0

        # Pricing per token (as of 2026-04)
        # claude-haiku-4-5: $0.8/1M input, $4/1M output
        self.input_cost_per_token = 0.0000008
        self.output_cost_per_token = 0.000004

    def complete(self, prompt: str, temperature: float = 0.3) -> str:
        """
        Get a completion from Claude.

        Args:
            prompt: The prompt to send
            temperature: Sampling temperature (ignored - not supported by Anthropic API)

        Returns:
            The completion text
        """
        response = self.client.messages.create(
            model=self.model,
            messages=[{"role": "user", "content": prompt}],
            max_tokens=1000,
        )

        # Track token usage
        if response.usage:
            self.total_input_tokens += response.usage.input_tokens
            self.total_output_tokens += response.usage.output_tokens

        return response.content[0].text

    def get_cost_usd(self) -> float:
        """Get total cost in USD."""
        input_cost = self.total_input_tokens * self.input_cost_per_token
        output_cost = self.total_output_tokens * self.output_cost_per_token
        return input_cost + output_cost


# Backward compatibility alias
OpenAILLMClient = AnthropicLLMClient


class MockLLMClient(LLMClient):
    """Mock LLM client for testing."""

    def __init__(self, responses: dict[str, str] | None = None):
        """
        Initialize mock client.

        Args:
            responses: Dict mapping prompt substrings to responses
        """
        self.responses = responses or {}
        self.call_count = 0

    def complete(self, prompt: str, temperature: float = 0.3) -> str:
        """
        Return a mock response.

        Args:
            prompt: The prompt
            temperature: Ignored

        Returns:
            A mock response
        """
        self.call_count += 1

        # Find a matching response
        for key, response in self.responses.items():
            if key in prompt:
                return response

        # Default response
        return json.dumps(
            {
                "criterion": "quality",
                "score": 3,
                "reasoning": "Mock response",
                "confidence": 0.5,
            }
        )

    def get_cost_usd(self) -> float:
        """Mock cost is always $0."""
        return 0.0
