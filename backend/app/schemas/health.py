"""Pydantic schemas for health check responses."""

from typing import Literal

from pydantic import BaseModel


class HealthResponse(BaseModel):
    """Health check payload reporting application and database status."""

    status: Literal["healthy", "degraded"]
    app_name: str
    environment: str
    database: Literal["connected", "disconnected"]
    details: str | None = None
