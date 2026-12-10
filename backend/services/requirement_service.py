"""Rule-based validation and classification services for extracted requirements."""

import re

from backend.schemas.analysis import (
    AIAnalysisPayload,
    AmbiguousPhraseItem,
    ExtractedRequirementItem,
    MissingDecisionItem,
    RequirementStatus,
)


class EvidenceValidationError(Exception):
    """Raised when LLM output contains unverified or fabricated evidence quotations."""

    def __init__(self, issues: list[str]) -> None:
        self.issues = issues
        super().__init__("; ".join(issues))


def _normalize_whitespace(text: str) -> str:
    return re.sub(r"\s+", " ", text).strip()


def _strip_surrounding_quotes(text: str) -> str:
    return text.strip().strip("\"'`“”‘’")


def quote_exists_in_request(quote: str | None, original_request: str) -> bool:
    """Verify that an evidence quotation genuinely appears in the original client request."""
    if not quote or not original_request:
        return False

    cleaned = _strip_surrounding_quotes(quote)
    if not cleaned:
        return False

    # 1. Exact substring check
    if cleaned in original_request:
        return True

    # 2. Whitespace-normalized, case-insensitive substring check
    norm_quote = _normalize_whitespace(cleaned).lower()
    norm_request = _normalize_whitespace(original_request).lower()
    if norm_quote and norm_quote in norm_request:
        return True

    return False


def extract_requirements(payload: AIAnalysisPayload) -> list[ExtractedRequirementItem]:
    """Return validated requirements from the AI payload."""
    return list(payload.requirements)


def classify_requirements(
    requirements: list[ExtractedRequirementItem],
    original_request: str,
    *,
    strict: bool = False,
) -> tuple[list[ExtractedRequirementItem], list[str]]:
    """
    Validate requirement classifications and evidence quotations against the original request.

    Rules enforced:
    - CONFIRMED and UNCLEAR items must have a verified evidence quotation from original_request.
    - MISSING items must never have a fabricated evidence quotation.
    - If a CONFIRMED item has an unverified/missing quotation:
      - In strict mode: raise EvidenceValidationError (allowing retry with feedback).
      - In non-strict mode: remove fabricated quote, downgrade to UNCLEAR, and record a warning.
    """
    validated: list[ExtractedRequirementItem] = []
    warnings: list[str] = []

    for item in requirements:
        req = item.model_copy()

        if req.status == RequirementStatus.MISSING:
            if req.evidence_quote and req.evidence_quote.strip():
                warnings.append(
                    f"Removed fabricated evidence quote from missing item: '{req.requirement}'."
                )
            req.evidence_quote = None
            validated.append(req)
            continue

        # CONFIRMED or UNCLEAR must have a genuine quote in original_request
        has_valid_quote = quote_exists_in_request(req.evidence_quote, original_request)
        if not has_valid_quote:
            issue = (
                f"Evidence quote '{req.evidence_quote}' for requirement "
                f"'{req.requirement}' was not found in the original request."
            )
            warnings.append(issue)
            if strict:
                continue

            req.evidence_quote = None
            if req.status == RequirementStatus.CONFIRMED:
                req.status = RequirementStatus.UNCLEAR
                req.clarification_needed = (
                    req.clarification_needed
                    or "Confirm this requirement explicitly with the client (no exact quote found in request)."
                )
            req.explanation = (
                f"{req.explanation} [Verification note: Evidence quotation could not be "
                f"verified verbatim in the original request and was removed.]"
            )
        else:
            req.evidence_quote = _strip_surrounding_quotes(req.evidence_quote or "")

        validated.append(req)

    if strict and warnings:
        raise EvidenceValidationError(warnings)

    return validated, warnings


def detect_ambiguous_phrases(
    payload: AIAnalysisPayload,
    original_request: str,
) -> list[AmbiguousPhraseItem]:
    """Filter and retain ambiguous phrases that genuinely appear in the original request."""
    verified: list[AmbiguousPhraseItem] = []
    seen: set[str] = set()
    for item in payload.ambiguous_phrases:
        phrase_clean = _strip_surrounding_quotes(item.phrase)
        key = phrase_clean.lower()
        if not phrase_clean or key in seen:
            continue
        if quote_exists_in_request(phrase_clean, original_request):
            seen.add(key)
            verified.append(
                AmbiguousPhraseItem(
                    phrase=phrase_clean,
                    reason=item.reason.strip(),
                    clarification=item.clarification.strip(),
                )
            )
    return verified


def identify_missing_information(payload: AIAnalysisPayload) -> list[MissingDecisionItem]:
    """Return deduplicated missing decisions ordered by importance (high -> medium -> low)."""
    priority_rank = {"high": 0, "medium": 1, "low": 2}
    seen: set[str] = set()
    items: list[MissingDecisionItem] = []
    for item in payload.missing_decisions:
        key = item.decision.strip().lower()
        if key and key not in seen:
            seen.add(key)
            items.append(item)
    items.sort(key=lambda x: priority_rank.get(x.importance.value, 9))
    return items
