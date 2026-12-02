from typing import Any, Dict, Optional
from pydantic import BaseModel, Field


class ProblemDetails(BaseModel):
    """RFC-7807 Problem Details for HTTP APIs."""
    type: str = Field(default="about:blank", description="A URI reference that identifies the problem type.")
    title: str = Field(description="A short, human-readable summary of the problem type.")
    status: int = Field(description="The HTTP status code.")
    detail: Optional[str] = Field(default=None, description="A human-readable explanation specific to this occurrence.")
    instance: Optional[str] = Field(default=None, description="A URI reference that identifies the specific occurrence.")
    extensions: Optional[Dict[str, Any]] = Field(default=None, description="Additional context-specific information.")
