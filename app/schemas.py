"""Strict Pydantic schemas for request validation and LLM output verification."""
import re
from typing import Literal

from fastapi import HTTPException
from pydantic import BaseModel, ConfigDict, Field, field_validator

ID_REGEX = re.compile(r"^[a-zA-Z0-9_\-+@.]{1,64}$")


def validate_id(value: str, field_name: str = "id") -> str:
    """Validate an identifier path or body parameter against the strict ID regex."""
    if not isinstance(value, str) or not ID_REGEX.fullmatch(value):
        raise HTTPException(status_code=422, detail=f"Invalid {field_name}")
    return value


class ChatIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    tenant_id: str = Field(..., min_length=1, max_length=64)
    customer_id: str = Field(..., min_length=1, max_length=64)
    message: str = Field(..., min_length=1, max_length=2000)

    @field_validator("tenant_id")
    @classmethod
    def _check_tenant(cls, v: str) -> str:
        if not ID_REGEX.fullmatch(v):
            raise ValueError("Invalid tenant_id format")
        return v

    @field_validator("customer_id")
    @classmethod
    def _check_customer(cls, v: str) -> str:
        if not ID_REGEX.fullmatch(v):
            raise ValueError("Invalid customer_id format")
        return v


class LLMResponse(BaseModel):
    model_config = ConfigDict(extra="forbid")

    reply: str = Field(..., min_length=1, max_length=1500)
    escalate: bool
    sentiment: Literal["positive", "neutral", "angry"]
    summary: str = Field(..., max_length=200)
