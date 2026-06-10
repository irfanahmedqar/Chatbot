from __future__ import annotations

from typing import Any


def detect_bias_flags(profile: dict[str, Any], agent_outputs: dict[str, Any]) -> list[str]:
    """Lightweight fairness checks — extend for production compliance."""
    flags: list[str] = []
    edu = agent_outputs.get("education_qualification", {})
    if edu.get("score", 0) < 3 and profile.get("experience"):
        flags.append("Experience may be undervalued relative to education score")
    skills = agent_outputs.get("skill_matching", {})
    if skills.get("score", 0) > 35 and agent_outputs.get("experience_evaluation", {}).get("alignment") == "Low":
        flags.append("Skill score high but experience alignment low — review for consistency")
    return flags
