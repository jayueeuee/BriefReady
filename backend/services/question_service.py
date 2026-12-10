"""Client clarification question prioritization and deduplication service."""

from backend.schemas.analysis import (
    ClientQuestionItem,
    ExtractedRequirementItem,
    MissingDecisionItem,
    RequirementStatus,
)


def generate_client_questions(
    questions: list[ClientQuestionItem],
    requirements: list[ExtractedRequirementItem],
    missing_decisions: list[MissingDecisionItem],
) -> list[ClientQuestionItem]:
    """
    Validate, deduplicate, and prioritize client questions.

    Ensures questions:
    - Are sorted high -> medium -> low.
    - Do not duplicate one another.
    - Backfill high-importance missing decisions if the model missed generating a question.
    """
    priority_rank = {"high": 0, "medium": 1, "low": 2}
    seen_questions: set[str] = set()
    result: list[ClientQuestionItem] = []

    for q in questions:
        text = q.question.strip()
        if not text:
            continue
        norm = text.lower().rstrip("?")
        if norm in seen_questions:
            continue
        seen_questions.add(norm)
        result.append(
            ClientQuestionItem(
                question=text if text.endswith("?") else f"{text}?",
                priority=q.priority,
                reason=q.reason.strip(),
                related_requirement=q.related_requirement.strip(),
            )
        )

    # Ensure high/medium unclear or missing items aren't left completely unaddressed if result is empty
    if not result:
        for req in requirements:
            if req.status in (RequirementStatus.UNCLEAR, RequirementStatus.MISSING):
                q_text = (
                    req.clarification_needed.strip()
                    if req.clarification_needed
                    else f"Could you clarify the exact requirements for '{req.requirement}'?"
                )
                if not q_text.endswith("?"):
                    q_text += "?"
                norm = q_text.lower().rstrip("?")
                if norm not in seen_questions:
                    seen_questions.add(norm)
                    result.append(
                        ClientQuestionItem(
                            question=q_text,
                            priority="high" if req.status == RequirementStatus.MISSING else "medium",
                            reason=req.explanation,
                            related_requirement=req.requirement,
                        )
                    )
        for missing in missing_decisions:
            q_text = f"What is your decision regarding {missing.decision.lower().rstrip('.')}?"
            norm = q_text.lower().rstrip("?")
            if norm not in seen_questions:
                seen_questions.add(norm)
                result.append(
                    ClientQuestionItem(
                        question=q_text,
                        priority=missing.importance,
                        reason=missing.reason,
                        related_requirement=missing.decision,
                    )
                )

    result.sort(key=lambda item: priority_rank.get(item.priority.value, 9))
    return result
