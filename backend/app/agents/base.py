from __future__ import annotations

from abc import ABC, abstractmethod
from typing import Any

from app.core.llm import LLMClient
from app.core.model_registry import get_model_registry

JSON_ONLY_RULE = (
    "You MUST respond with valid JSON only. No markdown, no explanations outside JSON. "
    "Use deterministic scoring. Temperature is low — be consistent."
)


class BaseAgent(ABC):
    name: str = "base_agent"

    def __init__(self, llm: LLMClient) -> None:
        self.llm = llm
        self.registry = get_model_registry()

    @property
    def model_id(self) -> str:
        return self.registry.get_model_for_agent(self.name)

    @property
    def system_prompt(self) -> str:
        spec = self.registry.get_spec(self.name)
        role = spec.description if spec else self.name
        return (
            f"You are the {self.name} agent in an AI hiring platform. "
            f"Specialization: {role}. {JSON_ONLY_RULE}"
        )

    async def complete_json(
        self, user_prompt: str, mock_response: dict[str, Any] | None = None, **kwargs: Any
    ) -> dict[str, Any]:
        return await self.llm.complete_json(
            agent_name=self.name,
            system_prompt=self.system_prompt,
            user_prompt=user_prompt,
            mock_response=mock_response,
            **kwargs,
        )

    @abstractmethod
    async def run(self, **kwargs: Any) -> dict[str, Any]:
        pass
