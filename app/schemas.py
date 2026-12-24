"""Pydantic request and response models."""

from datetime import date, datetime

from pydantic import BaseModel, ConfigDict, Field, HttpUrl, model_validator

from app.models import ApplicationStatus, Modality


class ApplicationBase(BaseModel):
    company: str = Field(min_length=2, max_length=120)
    role: str = Field(min_length=2, max_length=160)
    platform: str = Field(min_length=2, max_length=60, examples=["LinkedIn", "Indeed", "Computrabajo"])
    status: ApplicationStatus = ApplicationStatus.sent
    modality: Modality = Modality.remote
    location: str | None = Field(default=None, max_length=120)
    salary_min: int | None = Field(default=None, ge=0)
    salary_max: int | None = Field(default=None, ge=0)
    currency: str = Field(default="COP", min_length=3, max_length=3)
    url: HttpUrl | None = None
    notes: str | None = Field(default=None, max_length=2000)
    applied_on: date | None = None

    @model_validator(mode="after")
    def check_salary_range(self):
        if self.salary_min is not None and self.salary_max is not None and self.salary_max < self.salary_min:
            raise ValueError("salary_max must be greater than or equal to salary_min")
        return self


class ApplicationCreate(ApplicationBase):
    pass


class ApplicationUpdate(BaseModel):
    """Every field is optional: only the ones sent are changed."""

    company: str | None = Field(default=None, min_length=2, max_length=120)
    role: str | None = Field(default=None, min_length=2, max_length=160)
    platform: str | None = Field(default=None, min_length=2, max_length=60)
    status: ApplicationStatus | None = None
    modality: Modality | None = None
    location: str | None = Field(default=None, max_length=120)
    salary_min: int | None = Field(default=None, ge=0)
    salary_max: int | None = Field(default=None, ge=0)
    url: HttpUrl | None = None
    notes: str | None = Field(default=None, max_length=2000)
    applied_on: date | None = None


class ApplicationRead(ApplicationBase):
    model_config = ConfigDict(from_attributes=True)

    id: int
    url: str | None = None
    match_score: int | None = None
    created_at: datetime
    updated_at: datetime


class Page(BaseModel):
    items: list[ApplicationRead]
    total: int
    page: int
    page_size: int


class Stats(BaseModel):
    total: int
    by_status: dict[str, int]
    by_platform: dict[str, int]
    by_modality: dict[str, int]
    response_rate: float = Field(description="Share of submitted applications that reached interview or offer")
    average_match_score: float | None


class Profile(BaseModel):
    skills: list[str] = Field(min_length=1, max_length=60, examples=[["C#", ".NET", "SQL Server", "Vue.js", "Docker"]])
    years_experience: float = Field(ge=0, le=50, examples=[1.5])


class MatchRequest(BaseModel):
    offer_text: str = Field(min_length=30, max_length=20000)
    profile: Profile


class MatchResult(BaseModel):
    score: int = Field(ge=0, le=100)
    verdict: str
    required_skills: list[str]
    matched_skills: list[str]
    missing_skills: list[str]
    extra_skills: list[str] = Field(description="Profile skills the offer does not mention")
    required_years: int | None
    years_gap: float
    seniority: str
    modality: str | None
    advice: list[str]
