"""Public contract for the evidence-aware extraction endpoint."""

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


class StrictModel(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)


class PassportData(StrictModel):
    given_names: str | None
    surname: str | None
    passport_number: str | None
    nationality: str | None
    date_of_birth: str | None = Field(pattern=r"^\d{4}-\d{2}-\d{2}$")
    sex: Literal["F", "M", "X"] | None
    date_of_issue: str | None = Field(pattern=r"^\d{4}-\d{2}-\d{2}$")
    date_of_expiry: str | None = Field(pattern=r"^\d{4}-\d{2}-\d{2}$")
    issuing_country: str | None
    place_of_birth: str | None
    mrz: tuple[str, str] | None


class ModelInfo(StrictModel):
    id: str
    revision: str


class FieldEvidence(StrictModel):
    state: Literal["accepted", "unreadable", "conflicting", "ambiguous", "unsupported", "invalid"]
    sources: list[Literal["mrz", "visual"]]
    reason: str


class Checks(StrictModel):
    passport_number: bool | None = None
    date_of_birth: bool | None = None
    date_of_expiry: bool | None = None
    optional_data: bool | None = None
    composite: bool | None = None


class CaptureQuality(StrictModel):
    glare_suspected: bool | None
    mrz_readability: Literal["partial", "unreadable", "unlocated"]
    retake_recommended: bool = True
    recommendation: str


class Validation(StrictModel):
    mrz_detected: bool
    checks: Checks
    uncertain_fields: list[str]
    fields: dict[str, FieldEvidence]
    quality: CaptureQuality | None = Field(default=None, exclude_if=lambda value: value is None)


class ExtractionResponse(StrictModel):
    document_type: Literal["passport"] | None
    status: Literal["complete", "partial", "unreadable"]
    data: PassportData
    validation: Validation
    model: ModelInfo
    processing_time_ms: float = Field(ge=0, allow_inf_nan=False)
