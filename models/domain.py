"""Domain models for the Support Ticket Triage system."""
from datetime import datetime
from enum import Enum
from typing import Optional
from uuid import UUID, uuid4
from pydantic import BaseModel, Field, field_validator


class CustomerTier(str, Enum):
    """Customer subscription tier."""
    FREE = "free"
    PRO = "pro"
    ENTERPRISE = "enterprise"


class Channel(str, Enum):
    """Communication channel."""
    EMAIL = "email"
    CHAT = "chat"
    PHONE = "phone"
    WEB = "web"


class Priority(str, Enum):
    """Ticket priority levels."""
    P1 = "P1"  # Critical
    P2 = "P2"  # High
    P3 = "P3"  # Medium
    P4 = "P4"  # Low


class Category(str, Enum):
    """Ticket category classification."""
    BILLING = "billing"
    TECHNICAL = "technical"
    ACCOUNT = "account"
    FEATURE = "feature_request"
    BUG = "bug"
    GENERAL = "general"


class ConfidenceLevel(str, Enum):
    """Confidence level for triage decisions."""
    HIGH = "high"      # >= 0.9
    MEDIUM = "medium"  # >= 0.7
    LOW = "low"        # < 0.7


class Ticket(BaseModel):
    """Core domain entity representing a support ticket."""
    ticket_id: str = Field(..., pattern=r"^TCK-\d+$")
    customer_name: str
    customer_tier: CustomerTier
    ticket_text: str = Field(..., min_length=10, max_length=5000)
    channel: Channel
    created_at: datetime

    @field_validator("created_at", mode="before")
    @classmethod
    def parse_datetime(cls, value):
        """Parse ISO datetime strings."""
        if isinstance(value, str):
            return datetime.fromisoformat(value.replace("Z", "+00:00"))
        return value


class TriageResult(BaseModel):
    """Output of the triage process."""
    triage_id: UUID = Field(default_factory=uuid4)
    ticket_id: str
    category: Category
    priority: Priority
    queue: str
    summary: str = Field(..., max_length=200)
    confidence: float = Field(..., ge=0.0, le=1.0)
    escalate: bool
    confidence_level: str
    action: str
    reasoning: str
    processed_at: datetime = Field(default_factory=datetime.utcnow)
    model_version: str = "gpt-4o-mini-v1"
