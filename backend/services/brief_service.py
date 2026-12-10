"""Project brief and deliverables checklist generation and persistence services."""

from datetime import datetime, timezone

from sqlalchemy.orm import Session

from backend.core.dependencies import get_owned_analysis
from backend.models.deliverable import Deliverable
from backend.models.project_brief import ProjectBrief
from backend.models.user import User
from backend.schemas.analysis import (
    ClientQuestionItem,
    DeliverableChecklistItem,
    ExtractedRequirementItem,
    MissingDecisionItem,
    RequirementCategory,
    RequirementStatus,
)
from backend.schemas.brief import ProjectBriefSchema


def _clean_text_or_tbc(value: str | None) -> str:
    cleaned = (value or "").strip()
    return cleaned if cleaned else "To be confirmed"


def _dedupe_list(items: list[str]) -> list[str]:
    seen: set[str] = set()
    output: list[str] = []
    for item in items:
        cleaned = item.strip()
        if cleaned and cleaned.lower() not in seen:
            seen.add(cleaned.lower())
            output.append(cleaned)
    return output


def generate_project_brief(
    raw_brief: ProjectBriefSchema,
    requirements: list[ExtractedRequirementItem],
    missing_decisions: list[MissingDecisionItem],
    questions: list[ClientQuestionItem],
) -> ProjectBriefSchema:
    """
    Build a strictly grounded 13-section project brief.

    Rules enforced:
    - Never promote unclear or missing requirements into confirmed scope or deliverables.
    - Populate timeline only if a confirmed date requirement exists; otherwise 'To be confirmed'.
    - Populate open_questions and to_be_confirmed from validated unclear/missing items.
    """
    confirmed = [r for r in requirements if r.status == RequirementStatus.CONFIRMED]
    unclear = [r for r in requirements if r.status == RequirementStatus.UNCLEAR]
    missing = [r for r in requirements if r.status == RequirementStatus.MISSING]

    confirmed_dates = [r.requirement for r in confirmed if r.category == RequirementCategory.DATE]
    confirmed_acceptance = [
        r.requirement for r in confirmed if r.category == RequirementCategory.ACCEPTANCE_CRITERIA
    ]
    confirmed_responsibilities = [
        r.requirement
        for r in confirmed
        if r.category in (RequirementCategory.RESPONSIBILITY, RequirementCategory.CONTENT_ASSET)
    ]
    confirmed_constraints = [
        r.requirement
        for r in confirmed
        if r.category
        in (
            RequirementCategory.TECHNICAL_CONSTRAINT,
            RequirementCategory.PLATFORM,
            RequirementCategory.DEPENDENCY,
            RequirementCategory.BUDGET,
        )
    ]
    confirmed_deliverables = [
        r.requirement
        for r in confirmed
        if r.category in (RequirementCategory.DELIVERABLE, RequirementCategory.PAGE_OR_SCREEN)
    ]
    confirmed_functional = [
        r.requirement for r in confirmed if r.category == RequirementCategory.FEATURE
    ]

    # Timeline must only reflect confirmed timeline/date information
    if confirmed_dates:
        timeline = raw_brief.timeline.strip() if raw_brief.timeline.strip() else "; ".join(confirmed_dates)
        if timeline.lower() in ("to be confirmed", "tbc", "n/a", "none"):
            timeline = "; ".join(confirmed_dates)
    else:
        timeline = "To be confirmed"

    tbc_items = list(raw_brief.to_be_confirmed)
    for req in unclear:
        tbc_items.append(f"Clarification required: {req.requirement}")
    for req in missing:
        tbc_items.append(f"To be confirmed: {req.requirement}")
    for md in missing_decisions:
        tbc_items.append(f"To be confirmed: {md.decision}")

    open_questions = list(raw_brief.open_questions) or [q.question for q in questions]
    if questions:
        open_questions = _dedupe_list([q.question for q in questions] + open_questions)

    return ProjectBriefSchema(
        overview=_clean_text_or_tbc(raw_brief.overview),
        objectives=_clean_text_or_tbc(raw_brief.objectives),
        target_users=_clean_text_or_tbc(raw_brief.target_users),
        confirmed_scope=_dedupe_list(
            raw_brief.confirmed_scope or [r.requirement for r in confirmed]
        ),
        functional_requirements=_dedupe_list(
            raw_brief.functional_requirements or confirmed_functional
        ),
        technical_requirements=_dedupe_list(
            raw_brief.technical_requirements or confirmed_constraints
        ),
        deliverables=_dedupe_list(
            raw_brief.deliverables or confirmed_deliverables
        ),
        responsibilities=_dedupe_list(
            raw_brief.responsibilities or confirmed_responsibilities
        ),
        constraints=_dedupe_list(
            raw_brief.constraints or confirmed_constraints
        ),
        timeline=timeline,
        acceptance_criteria=_dedupe_list(
            raw_brief.acceptance_criteria or confirmed_acceptance
        ),
        open_questions=_dedupe_list(open_questions),
        to_be_confirmed=_dedupe_list(tbc_items),
    )


def generate_deliverables_checklist(
    raw_checklist: list[DeliverableChecklistItem],
    requirements: list[ExtractedRequirementItem],
) -> list[DeliverableChecklistItem]:
    """
    Ensure the deliverables checklist only contains items grounded in confirmed requirements.

    Never invents deliverables for unclear or missing items.
    """
    confirmed_reqs = [r for r in requirements if r.status == RequirementStatus.CONFIRMED]
    if not confirmed_reqs:
        return []

    confirmed_texts = [r.requirement.lower() for r in confirmed_reqs]
    grounded_items: list[DeliverableChecklistItem] = []
    seen_titles: set[str] = set()

    for item in raw_checklist:
        src_lower = item.source_requirement.strip().lower()
        # Verify source_requirement relates to at least one confirmed requirement
        matches_confirmed = any(
            src_lower in conf or conf in src_lower
            or any(word in conf for word in src_lower.split() if len(word) > 3)
            for conf in confirmed_texts
        )
        if not matches_confirmed:
            continue
        title_key = item.title.strip().lower()
        if title_key and title_key not in seen_titles:
            seen_titles.add(title_key)
            grounded_items.append(
                DeliverableChecklistItem(
                    title=item.title.strip(),
                    description=item.description.strip(),
                    source_requirement=item.source_requirement.strip(),
                    is_completed=False,
                )
            )

    # Backfill from confirmed deliverable/page/feature requirements if AI checklist was empty
    if not grounded_items:
        for req in confirmed_reqs:
            if req.category in (
                RequirementCategory.DELIVERABLE,
                RequirementCategory.PAGE_OR_SCREEN,
                RequirementCategory.FEATURE,
            ):
                title_key = req.requirement.strip().lower()
                if title_key not in seen_titles:
                    seen_titles.add(title_key)
                    grounded_items.append(
                        DeliverableChecklistItem(
                            title=req.requirement.strip()[:200],
                            description=req.explanation.strip(),
                            source_requirement=req.requirement.strip(),
                            is_completed=False,
                        )
                    )

    return grounded_items


def get_brief_for_analysis(analysis_id: int, user: User, db: Session) -> ProjectBrief:
    """Fetch the owned ProjectBrief record."""
    analysis = get_owned_analysis(analysis_id, user, db)
    if analysis.project_brief is None:
        brief = ProjectBrief(
            analysis_id=analysis.id,
            brief_json=ProjectBriefSchema().model_dump(),
        )
        db.add(brief)
        db.commit()
        db.refresh(brief)
        return brief
    return analysis.project_brief


def update_brief_for_analysis(
    analysis_id: int,
    brief_data: ProjectBriefSchema,
    user: User,
    db: Session,
) -> ProjectBrief:
    """Update and persist an edited ProjectBrief."""
    brief_record = get_brief_for_analysis(analysis_id, user, db)
    brief_record.brief_json = brief_data.model_dump()
    brief_record.edited_at = datetime.now(timezone.utc)
    db.commit()
    db.refresh(brief_record)
    return brief_record


def get_checklist_for_analysis(analysis_id: int, user: User, db: Session) -> list[Deliverable]:
    """Return ordered checklist deliverables for an owned analysis."""
    analysis = get_owned_analysis(analysis_id, user, db)
    return list(analysis.deliverables)


def toggle_deliverable_completion(
    deliverable_id: int,
    is_completed: bool,
    user: User,
    db: Session,
) -> Deliverable | None:
    """Toggle a deliverable item's completion flag after verifying ownership."""
    deliverable = db.get(Deliverable, deliverable_id)
    if deliverable is None or deliverable.analysis is None or deliverable.analysis.user_id != user.id:
        return None
    deliverable.is_completed = is_completed
    db.commit()
    db.refresh(deliverable)
    return deliverable
