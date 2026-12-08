from typing import Literal

from pydantic import BaseModel, Field

from app.schemas.reports import ReportCategory


class ExtractedAttributes(BaseModel):
    category: ReportCategory
    item_type: str = Field(
        ..., description="Specific item type, e.g., 'over-ear headphones', 'bifold wallet'"
    )
    primary_color: str = Field(..., description="Normalized lowercase primary color")
    secondary_color: str | None = Field(default=None)
    material: str | None = Field(default=None)
    brand_model: str | None = Field(default=None)
    shape_size: str | None = Field(default=None)
    distinctive_features: list[str] = Field(default_factory=list)
    visible_text: list[str] = Field(default_factory=list)
    image_quality: Literal["clear", "blurry", "dark", "partial", "no_image"] = "no_image"


class MatchScoreBreakdown(BaseModel):
    attribute_score: float = Field(..., ge=0.0, le=1.0)
    semantic_score: float = Field(..., ge=0.0, le=1.0)
    location_score: float = Field(..., ge=0.0, le=1.0)
    time_score: float = Field(..., ge=0.0, le=1.0)
    total_score: float = Field(..., ge=0.0, le=1.0)
    matching_evidence: list[str] = Field(default_factory=list)
    conflicting_evidence: list[str] = Field(default_factory=list)
    conflict_flags: list[str] = Field(default_factory=list)
    evidence_label: Literal["Strong Evidence", "Moderate Evidence", "Weak Evidence"]


class GeneratedQuestion(BaseModel):
    question_text: str = Field(..., min_length=8, max_length=400)
    expected_evidence_hint: str = Field(..., min_length=3, max_length=400)


class GeneratedQuestionsOutput(BaseModel):
    questions: list[GeneratedQuestion] = Field(..., min_length=2, max_length=3)


class QuestionEvaluation(BaseModel):
    question_index: int = Field(..., ge=0)
    verdict: Literal["consistent", "inconsistent", "vague"]
    reasoning: str = Field(..., min_length=5, max_length=500)


class InvestigationEvaluationOutput(BaseModel):
    overall_recommendation: Literal[
        "recommended_approve", "needs_info", "suspicious", "escalate_dispute"
    ]
    summary: str = Field(..., min_length=10, max_length=800)
    suspicion_flags: list[str] = Field(default_factory=list)
    question_evaluations: list[QuestionEvaluation]

