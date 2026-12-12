"""Pydantic schemas for AI analysis, requirements, questions, and API responses."""

from datetime import datetime
from enum import Enum

from pydantic import BaseModel, ConfigDict, Field, field_validator

from backend.schemas.brief import DeliverableResponse, ProjectBriefSchema


class RequirementCategory(str, Enum):
    DELIVERABLE = "deliverable"
    FEATURE = "feature"
    PAGE_OR_SCREEN = "page_or_screen"
    TECHNICAL_CONSTRAINT = "technical_constraint"
    PLATFORM = "platform"
    DATE = "date"
    BUDGET = "budget"
    RESPONSIBILITY = "responsibility"
    CONTENT_ASSET = "content_asset"
    ACCEPTANCE_CRITERIA = "acceptance_criteria"
    DEPENDENCY = "dependency"
    OTHER = "other"


_CATEGORY_ALIASES = {
    "constraint": RequirementCategory.TECHNICAL_CONSTRAINT.value,
    "technical": RequirementCategory.TECHNICAL_CONSTRAINT.value,
    "tech": RequirementCategory.TECHNICAL_CONSTRAINT.value,
    "page": RequirementCategory.PAGE_OR_SCREEN.value,
    "pages": RequirementCategory.PAGE_OR_SCREEN.value,
    "screen": RequirementCategory.PAGE_OR_SCREEN.value,
    "screens": RequirementCategory.PAGE_OR_SCREEN.value,
    "deadline": RequirementCategory.DATE.value,
    "timeline": RequirementCategory.DATE.value,
    "dates": RequirementCategory.DATE.value,
    "cost": RequirementCategory.BUDGET.value,
    "pricing": RequirementCategory.BUDGET.value,
    "content": RequirementCategory.CONTENT_ASSET.value,
    "assets": RequirementCategory.CONTENT_ASSET.value,
    "acceptance": RequirementCategory.ACCEPTANCE_CRITERIA.value,
    "dependencies": RequirementCategory.DEPENDENCY.value,
    "deliverables": RequirementCategory.DELIVERABLE.value,
    "features": RequirementCategory.FEATURE.value,
    "responsibilities": RequirementCategory.RESPONSIBILITY.value,
}


class RequirementStatus(str, Enum):
    CONFIRMED = "confirmed"
    UNCLEAR = "unclear"
    MISSING = "missing"


class PriorityLevel(str, Enum):
    HIGH = "high"
    MEDIUM = "medium"
    LOW = "low"


class ExtractedRequirementItem(BaseModel):
    requirement: str = Field(..., min_length=1)
    category: RequirementCategory = RequirementCategory.OTHER
    status: RequirementStatus
    evidence_quote: str | None = None
    explanation: str = Field(..., min_length=1)
    clarification_needed: str | None = None

    @field_validator("category", mode="before")
    @classmethod
    def normalize_category(cls, value: object) -> str:
        if isinstance(value, RequirementCategory):
            return value.value
        if isinstance(value, str):
            cleaned = value.strip().lower().replace(" ", "_").replace("-", "_")
            if cleaned in _CATEGORY_ALIASES:
                return _CATEGORY_ALIASES[cleaned]
            valid = {item.value for item in RequirementCategory}
            return cleaned if cleaned in valid else RequirementCategory.OTHER.value
        return RequirementCategory.OTHER.value

    @field_validator("status", mode="before")
    @classmethod
    def normalize_status(cls, value: object) -> str:
        if isinstance(value, RequirementStatus):
            return value.value
        if isinstance(value, str):
            return value.strip().lower()
        raise ValueError("Invalid requirement status")


class AmbiguousPhraseItem(BaseModel):
    phrase: str = Field(..., min_length=1)
    reason: str = Field(..., min_length=1)
    clarification: str = Field(..., min_length=1)


class MissingDecisionItem(BaseModel):
    decision: str = Field(..., min_length=1)
    importance: PriorityLevel
    reason: str = Field(..., min_length=1)

    @field_validator("importance", mode="before")
    @classmethod
    def normalize_importance(cls, value: object) -> str:
        if isinstance(value, PriorityLevel):
            return value.value
        if isinstance(value, str):
            return value.strip().lower()
        return PriorityLevel.MEDIUM.value


class ClientQuestionItem(BaseModel):
    question: str = Field(..., min_length=1)
    priority: PriorityLevel
    reason: str = Field(..., min_length=1)
    related_requirement: str = Field(default="")

    @field_validator("priority", mode="before")
    @classmethod
    def normalize_priority(cls, value: object) -> str:
        if isinstance(value, PriorityLevel):
            return value.value
        if isinstance(value, str):
            return value.strip().lower()
        return PriorityLevel.MEDIUM.value


class DeliverableChecklistItem(BaseModel):
    title: str = Field(..., min_length=1)
    description: str = Field(..., min_length=1)
    source_requirement: str = Field(..., min_length=1)
    is_completed: bool = False


class AIAnalysisPayload(BaseModel):
    """Structured AI analysis payload validated with Pydantic."""

    project_title: str | None = None
    original_request: str = ""
    summary: str = Field(..., min_length=1)
    requirements: list[ExtractedRequirementItem] = Field(default_factory=list)
    ambiguous_phrases: list[AmbiguousPhraseItem] = Field(default_factory=list)
    missing_decisions: list[MissingDecisionItem] = Field(default_factory=list)
    client_questions: list[ClientQuestionItem] = Field(default_factory=list)
    deliverables_checklist: list[DeliverableChecklistItem] = Field(default_factory=list)
    project_brief: ProjectBriefSchema = Field(default_factory=ProjectBriefSchema)


class CreateAnalysisRequest(BaseModel):
    project_title: str | None = Field(default=None, max_length=255)
    original_request: str = Field(..., min_length=1)

    @field_validator("project_title")
    @classmethod
    def clean_title(cls, value: str | None) -> str | None:
        if value is None:
            return None
        cleaned = value.strip()
        return cleaned or None

    @field_validator("original_request")
    @classmethod
    def validate_non_empty_request(cls, value: str) -> str:
        if not value or not value.strip():
            raise ValueError("Client project request cannot be empty.")
        return value


class RequirementResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    analysis_id: int
    requirement_text: str
    category: str
    status: str
    evidence_quote: str | None = None
    explanation: str
    clarification_needed: str | None = None
    sort_order: int


class ClientQuestionResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    analysis_id: int
    question: str
    priority: str
    reason: str
    related_requirement: str | None = None
    sort_order: int


class AnalysisCounts(BaseModel):
    confirmed: int = 0
    unclear: int = 0
    missing: int = 0
    questions: int = 0
    deliverables_total: int = 0
    deliverables_completed: int = 0


class AnalysisSummaryResponse(BaseModel):
    id: int
    project_title: str | None
    summary: str
    model_name: str
    analysis_status: str
    created_at: datetime
    updated_at: datetime
    counts: AnalysisCounts


class AnalysisDetailResponse(BaseModel):
    id: int
    user_id: int
    project_title: str | None
    original_request: str
    summary: str
    model_name: str
    analysis_status: str
    created_at: datetime
    updated_at: datetime
    counts: AnalysisCounts
    requirements: list[RequirementResponse]
    ambiguous_phrases: list[AmbiguousPhraseItem]
    missing_decisions: list[MissingDecisionItem]
    client_questions: list[ClientQuestionResponse]
    deliverables: list[DeliverableResponse]
    project_brief: ProjectBriefSchema
    brief_edited_at: datetime | None = None


class DashboardStatsResponse(BaseModel):
    total_analyses: int
    total_confirmed: int
    total_unclear: int
    total_missing: int
    recent_analyses: list[AnalysisSummaryResponse]
