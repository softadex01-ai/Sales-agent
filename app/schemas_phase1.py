"""Pydantic schemas for Phase 1 auth, admin, and company endpoints."""
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


class LoginIn(BaseModel):
    model_config = ConfigDict(extra="forbid")
    email: str = Field(..., min_length=3, max_length=255)
    password: str = Field(..., min_length=1, max_length=256)


class RefreshIn(BaseModel):
    model_config = ConfigDict(extra="forbid")
    refresh_token: str | None = Field(default=None, max_length=256)


class AcceptInviteIn(BaseModel):
    model_config = ConfigDict(extra="forbid")
    token: str = Field(..., min_length=10, max_length=256)
    password: str = Field(..., min_length=1, max_length=256)


class ForgotPasswordIn(BaseModel):
    model_config = ConfigDict(extra="forbid")
    email: str = Field(..., min_length=3, max_length=255)


class ResetPasswordIn(BaseModel):
    model_config = ConfigDict(extra="forbid")
    token: str = Field(..., min_length=10, max_length=256)
    password: str = Field(..., min_length=1, max_length=256)


class PlanCreateIn(BaseModel):
    model_config = ConfigDict(extra="forbid")
    name: str = Field(..., min_length=1, max_length=64)
    max_messages_per_month: int = Field(default=1000, ge=1)
    max_manuals: int = Field(default=5, ge=1)
    max_team_seats: int = Field(default=5, ge=1)


class CompanyCreateIn(BaseModel):
    model_config = ConfigDict(extra="forbid")
    slug: str = Field(..., min_length=1, max_length=64, pattern=r"^[a-z0-9\-]{1,64}$")
    name: str = Field(..., min_length=1, max_length=200)
    plan_id: str | None = Field(default=None, max_length=64)
    daily_token_budget: int = Field(default=50000, ge=100)
    ticket_prefix: str = Field(default="TKT", min_length=2, max_length=10)


class CompanyUpdateIn(BaseModel):
    model_config = ConfigDict(extra="forbid")
    name: str | None = Field(default=None, min_length=1, max_length=200)
    plan_id: str | None = Field(default=None, max_length=64)
    daily_token_budget: int | None = Field(default=None, ge=100)


class InviteIn(BaseModel):
    model_config = ConfigDict(extra="forbid")
    email: str = Field(..., min_length=3, max_length=255)
    role: Literal["company_admin", "team_member"] = "team_member"


class TeamUpdateIn(BaseModel):
    model_config = ConfigDict(extra="forbid")
    role: Literal["company_admin", "team_member"] | None = None
    status: Literal["active", "disabled"] | None = None


class SettingsUpdateIn(BaseModel):
    model_config = ConfigDict(extra="forbid")
    name: str | None = Field(default=None, min_length=1, max_length=200)
    persona: str | None = Field(default=None, max_length=2000)
    escalation_keywords: list[str] | None = None
