from __future__ import annotations

from typing import Any


def score_tier(score: float) -> str:
    if score >= 90:
        return "green"
    if score >= 70:
        return "yellow"
    return "red"


def rank_candidates(candidates: list[dict[str, Any]]) -> list[dict[str, Any]]:
    sorted_list = sorted(
        candidates,
        key=lambda c: float(c.get("final_score") or 0),
        reverse=True,
    )
    for i, c in enumerate(sorted_list):
        c["rank"] = i + 1
        c["tier"] = score_tier(float(c.get("final_score") or 0))
        c["is_top_3"] = i < 3
    return sorted_list
