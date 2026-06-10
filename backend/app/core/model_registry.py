"""Per-agent model assignments (Ollama / OpenAI-compatible local inference)."""

from __future__ import annotations

from dataclasses import dataclass
from enum import Enum

from app.core.config import get_settings


class ModelFamily(str, Enum):
    QWEN2_5_7B = "qwen2.5_7b"
    MISTRAL_7B = "mistral_7b"
    LLAMA3_8B = "llama3_8b"


@dataclass(frozen=True)
class AgentModelSpec:
    agent_name: str
    model_family: ModelFamily
    description: str


# Canonical agent → model mapping per product spec
AGENT_MODEL_SPECS: dict[str, AgentModelSpec] = {
    "jd_analyst": AgentModelSpec(
        "jd_analyst",
        ModelFamily.QWEN2_5_7B,
        "Qwen2.5 7B Instruct — structured job understanding",
    ),
    "cv_parser": AgentModelSpec(
        "cv_parser",
        ModelFamily.MISTRAL_7B,
        "Mistral 7B Instruct v0.3 — fast clean extraction",
    ),
    "skill_matching": AgentModelSpec(
        "skill_matching",
        ModelFamily.QWEN2_5_7B,
        "Qwen2.5 7B Instruct — accurate scoring + JSON",
    ),
    "experience_evaluation": AgentModelSpec(
        "experience_evaluation",
        ModelFamily.QWEN2_5_7B,
        "Qwen2.5 7B Instruct — timeline / seniority reasoning",
    ),
    "education_qualification": AgentModelSpec(
        "education_qualification",
        ModelFamily.QWEN2_5_7B,
        "Qwen2.5 7B Instruct — degree / certification fit",
    ),
    "project_evaluation": AgentModelSpec(
        "project_evaluation",
        ModelFamily.MISTRAL_7B,
        "Mistral 7B Instruct v0.3 — fast project summarization",
    ),
    "semantic_intelligence": AgentModelSpec(
        "semantic_intelligence",
        ModelFamily.QWEN2_5_7B,
        "Qwen2.5 7B — contextual reasoning (embeddings: BGE/E5)",
    ),
    "hr_decision": AgentModelSpec(
        "hr_decision",
        ModelFamily.LLAMA3_8B,
        "LLaMA 3.1 8B Instruct — human-like hiring judgment",
    ),
}


class ModelRegistry:
    def __init__(self) -> None:
        self.settings = get_settings()

    def resolve(self, family: ModelFamily) -> str:
        mapping = {
            ModelFamily.QWEN2_5_7B: self.settings.model_qwen2_5_7b,
            ModelFamily.MISTRAL_7B: self.settings.model_mistral_7b,
            ModelFamily.LLAMA3_8B: self.settings.model_llama3_8b,
        }
        return mapping[family]

    def get_model_for_agent(self, agent_name: str) -> str:
        spec = AGENT_MODEL_SPECS.get(agent_name)
        if not spec:
            return self.settings.model_qwen2_5_7b
        return self.resolve(spec.model_family)

    def get_spec(self, agent_name: str) -> AgentModelSpec | None:
        return AGENT_MODEL_SPECS.get(agent_name)

    def list_assignments(self) -> list[dict[str, str]]:
        rows = []
        for name, spec in AGENT_MODEL_SPECS.items():
            rows.append(
                {
                    "agent": name,
                    "model_family": spec.model_family.value,
                    "model_id": self.get_model_for_agent(name),
                    "description": spec.description,
                }
            )
        rows.append(
            {
                "agent": "semantic_embeddings",
                "model_family": "bge_e5",
                "model_id": self.settings.embedding_model,
                "description": "BGE-small / E5 — similarity scoring for Semantic Agent",
            }
        )
        return rows


_registry: ModelRegistry | None = None


def get_model_registry() -> ModelRegistry:
    global _registry
    if _registry is None:
        _registry = ModelRegistry()
    return _registry
