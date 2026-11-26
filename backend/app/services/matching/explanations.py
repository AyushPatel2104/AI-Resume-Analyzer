from typing import Any

from app.schemas import ParsedProfile, SkillGapItem


def extraction_likely_unreliable(resume_text: str, profile: ParsedProfile) -> bool:
    """True when parsed text/structure is too weak to treat missing skills as definitive."""
    text = (resume_text or profile.raw_text_preview or "").strip()
    if len(text) < 120:
        return True
    structured_sparse = not profile.skills and not profile.experience and not profile.projects
    if structured_sparse and len(text) < 400:
        return True
    return False


def build_skill_gaps(skill_data: dict[str, Any], *, extraction_unreliable: bool = False) -> list[SkillGapItem]:
    gaps: list[SkillGapItem] = []
    for skill in skill_data["missing_required_skills"]:
        if skill.lower() in {p.lower() for p in skill_data.get("partial_matches", [])}:
            gaps.append(
                SkillGapItem(
                    item=skill,
                    severity="important",
                    detail=f"{skill} appears partially in the resume but evidence is unclear.",
                )
            )
        elif extraction_unreliable:
            gaps.append(
                SkillGapItem(
                    item=skill,
                    severity="important",
                    detail=(
                        f"{skill} is listed as required, but extraction quality is low — "
                        "confirm it is absent before treating this as a definite gap."
                    ),
                )
            )
        else:
            gaps.append(
                SkillGapItem(
                    item=skill,
                    severity="critical",
                    detail=f"{skill} is required by the job but no clear evidence was found on the resume.",
                )
            )
    for skill in skill_data["missing_preferred_skills"]:
        detail = (
            f"{skill} is preferred/secondary and was not clearly detected."
            if not extraction_unreliable
            else (
                f"{skill} is preferred; low extraction quality — verify the resume text before assuming it is missing."
            )
        )
        gaps.append(
            SkillGapItem(
                item=skill,
                severity="optional",
                detail=detail,
            )
        )
    return gaps


def build_strengths_weaknesses(
    *,
    skill_data: dict[str, Any],
    semantic_score: float | None,
    semantic_method: str,
    text_similarity: float,
    experience: dict[str, Any],
    education: dict[str, Any],
    projects: dict[str, Any],
    seniority: dict[str, Any],
    extraction_unreliable: bool = False,
) -> tuple[list[str], list[str]]:
    strengths: list[str] = []
    weaknesses: list[str] = []

    for skill in skill_data["matched_required_skills"][:5]:
        strengths.append(f"{skill} directly matches a required skill.")
    if semantic_score is not None and semantic_method == "sentence_transformer" and semantic_score >= 60:
        strengths.append("Resume language is semantically similar to the job description (local embedding model).")
    elif text_similarity >= 60:
        strengths.append("Resume wording overlaps with the job description (TF-IDF text similarity — not deep semantic AI).")

    for entry in experience.get("entries", [])[:3]:
        strengths.append(f"Relevant experience: {entry}.")
    for project in projects.get("relevant_projects", [])[:2]:
        strengths.append(f"Project evidence: {project}.")

    missing_prefix = "Required skill " if not extraction_unreliable else "Required skill (unverified due to weak extraction): "
    for skill in skill_data["missing_required_skills"][:5]:
        suffix = "no clear evidence was found." if not extraction_unreliable else "not detected in parsed text — may still exist in the file."
        weaknesses.append(f"{missing_prefix}{skill} — {suffix}")
    if semantic_score is not None and semantic_score < 40:
        weaknesses.append("Semantic similarity to the job description is low.")
    elif semantic_score is None and text_similarity < 40:
        weaknesses.append("Low textual overlap with the job description; consider mirroring role-specific keywords.")
    if education.get("specified") and education.get("score") == 0.0:
        weaknesses.append("Job lists education requirements that were not detected on the resume.")
    if seniority.get("available") and seniority.get("score", 100) < 50:
        weaknesses.append(
            f"Seniority alignment is weak (job: {seniority.get('job_level')}, resume signal: {seniority.get('resume_level')})."
        )

    return strengths[:8], weaknesses[:8]


def build_recommendations(
    skill_data: dict[str, Any],
    profile: ParsedProfile,
    job_description: str,
    *,
    extraction_unreliable: bool = False,
) -> list[str]:
    recs: list[str] = []
    missing = skill_data["missing_required_skills"]
    if missing:
        if extraction_unreliable:
            recs.append(
                "Parsed text is limited — verify whether these required skills are truly absent before editing: "
                + ", ".join(missing[:5])
                + "."
            )
        else:
            recs.append(
                "Add or emphasize required skills if you have them: "
                + ", ".join(missing[:5])
                + "."
            )
    if not profile.experience:
        recs.append("Include experience entries with titles, tenure, and impact bullets.")
    if skill_data["missing_preferred_skills"]:
        recs.append(
            "Preferred skills to highlight if applicable: "
            + ", ".join(skill_data["missing_preferred_skills"][:4])
            + "."
        )
    if "years" in job_description.lower():
        recs.append("Mirror explicit years-of-experience requirements when accurate.")
    recs.append("Quantify outcomes in experience and project bullets where possible.")
    return recs[:6]