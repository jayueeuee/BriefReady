"""Pydantic schemas for editable project briefs and deliverables checklist."""

from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field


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
