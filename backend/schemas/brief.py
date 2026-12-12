"""Pydantic schemas for editable project briefs and deliverables checklist."""

from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field, field_validator


class ProjectBriefSchema(BaseModel):
    """13-section editable project brief grounded in confirmed requirements."""

    overview: str = Field(default="To be confirmed")
    objectives: str = Field(default="To be confirmed")
    target_users: str = Field(default="To be confirmed")
    confirmed_scope: list[str] = Field(default_factory=list)
    functional_requirements: list[str] = Field(default_factory=list)
    technical_requirements: list[str] = Field(default_factory=list)
    deliverables: list[str] = Field(default_factory=list)
    responsibilities: list[str] = Field(default_factory=list)
    constraints: list[str] = Field(default_factory=list)
    timeline: str = Field(default="To be confirmed")
    acceptance_criteria: list[str] = Field(default_factory=list)
    open_questions: list[str] = Field(default_factory=list)
    to_be_confirmed: list[str] = Field(default_factory=list)

    @field_validator("overview", "objectives", "target_users", "timeline", mode="before")
    @classmethod
    def normalize_text_field(cls, value: object) -> str:
        if value is None:
            return "To be confirmed"
        if isinstance(value, list):
            joined = "; ".join(str(v).strip() for v in value if str(v).strip())
            return joined or "To be confirmed"
        cleaned = str(value).strip()
        return cleaned or "To be confirmed"

    @field_validator(
        "confirmed_scope",
        "functional_requirements",
        "technical_requirements",
        "deliverables",
        "responsibilities",
        "constraints",
        "acceptance_criteria",
        "open_questions",
        "to_be_confirmed",
        mode="before",
    )
    @classmethod
    def normalize_list_field(cls, value: object) -> list[str]:
        if value is None:
            return []
        if isinstance(value, list):
            return [str(item).strip() for item in value if str(item).strip()]
        if isinstance(value, dict):
            items: list[str] = []
            for k, v in value.items():
                v_str = str(v).strip()
                if v_str and v_str.lower() not in ("to be confirmed", "tbc", "none", "n/a"):
                    items.append(f"{k}: {v_str}")
            return items
        cleaned = str(value).strip()
        if cleaned.lower() in ("", "to be confirmed", "tbc", "none", "n/a"):
            return []
        return [cleaned]


class ProjectBriefResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    analysis_id: int
    brief: ProjectBriefSchema
    edited_at: datetime


class ProjectBriefUpdateRequest(BaseModel):
    brief: ProjectBriefSchema


class DeliverableResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    analysis_id: int
    title: str
    description: str
    source_requirement: str
    is_completed: bool
    sort_order: int


class DeliverableUpdateRequest(BaseModel):
    is_completed: bool
