"""Rule-based scoring for mock/demo mode when OpenAI key is absent."""

from __future__ import annotations

from typing import Any


def _norm(s: str) -> str:
    return s.lower().strip()


def skill_score(jd: dict[str, Any], profile: dict[str, Any]) -> dict[str, Any]:
    must = [_norm(s) for s in jd.get("must_have_skills", [])]
    cv = [_norm(s) for s in profile.get("skills", []) + profile.get("tools_technologies", [])]
    matched, missing, related = [], [], []
    for m in must:
        if any(m in c or c in m for c in cv):
            matched.append(m.title())
        else:
            missing.append(m.title())
    for c in cv:
        if c not in [_norm(x) for x in matched] and any(w in c for w in ("api", "docker", "redis", "async")):
            related.append(c.title())
    ratio = len(matched) / max(len(must), 1)
    score = round(min(40, ratio * 40 + len(related) * 2), 1)
    return {"score": score, "matched_skills": matched, "missing_skills": missing, "related_skills": related[:5]}


def experience_score(jd: dict[str, Any], profile: dict[str, Any]) -> dict[str, Any]:
    years = float(profile.get("total_experience_years", 0))
    exp_range = jd.get("experience_range", "3-5")
    target = 4.0
    if "3" in exp_range:
        target = 4.0
    delta = abs(years - target)
    score = max(0, min(25, 25 - delta * 5))
    alignment = "High" if delta <= 1 else "Medium" if delta <= 2 else "Low"
    return {
        "score": round(score, 1),
        "experience_summary": f"{years} years total experience vs JD range {exp_range}.",
        "alignment": alignment,
    }


def education_score(jd: dict[str, Any], profile: dict[str, Any]) -> dict[str, Any]:
    edu = profile.get("education", [])
    req = _norm(jd.get("education_requirements", ""))
    score = 5.0
    fit = "Partial fit"
    for e in edu:
        deg = _norm(str(e.get("degree", "")))
        if "bachelor" in deg or "b.s" in deg or "m.s" in deg or "master" in deg:
            score = 9.0 if "master" in deg or "m.s" in deg else 8.0
            fit = f"{e.get('degree')} aligns with requirements."
    if "bachelor" in req and score < 7:
        score = 6.0
    return {"score": score, "education_fit": fit}


def project_score(jd: dict[str, Any], profile: dict[str, Any]) -> dict[str, Any]:
    projects = profile.get("projects", [])
    jd_words = set(" ".join(jd.get("key_responsibilities", []) + jd.get("must_have_skills", [])).lower().split())
    highlights = []
    relevance = 0
    for p in projects:
        blob = _norm(f"{p.get('name','')} {p.get('description','')}")
        hits = sum(1 for w in jd_words if len(w) > 3 and w in blob)
        if hits > 0:
            relevance += 1
            highlights.append(p.get("name", "Project"))
    score = min(15, 5 + relevance * 4)
    strength = "Strong" if score >= 12 else "Moderate" if score >= 8 else "Weak"
    return {"score": float(score), "project_strength": strength, "highlights": highlights}


def semantic_score(jd: dict[str, Any], profile: dict[str, Any], similarity: float) -> dict[str, Any]:
    score = min(10, max(3, similarity * 12))
    return {
        "score": round(score, 1),
        "semantic_similarity": round(similarity, 4),
        "reasoning": "Heuristic semantic fit based on skill/responsibility overlap.",
    }
