"""SQLAlchemy ORM models for persistence layer."""
from datetime import datetime
from uuid import uuid4
from sqlalchemy import (
    Column, String, Text, DateTime, Boolean, 
    Numeric, ForeignKey, Index
)
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import declarative_base, relationship

Base = declarative_base()


class TicketORM(Base):
    """Ticket table with customer and content details."""
    __tablename__ = "tickets"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid4)
    ticket_id = Column(String(50), unique=True, nullable=False)
    customer_name = Column(String(255), nullable=False)
    customer_tier = Column(String(50), nullable=False)
    ticket_text = Column(Text, nullable=False)
    channel = Column(String(50), nullable=False)
    created_at = Column(DateTime(timezone=True), nullable=False)
    received_at = Column(DateTime(timezone=True), default=datetime.utcnow)

    # Relationships
    triage_results = relationship("TriageResultORM", back_populates="ticket")

    __table_args__ = (
        Index("idx_tickets_ticket_id", "ticket_id"),
        Index("idx_tickets_customer_tier", "customer_tier"),
    )


class TriageResultORM(Base):
    """Triage result with classification and routing details."""
    __tablename__ = "triage_results"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid4)
    ticket_id = Column(UUID(as_uuid=True), ForeignKey("tickets.id"), nullable=False)
    category = Column(String(50), nullable=False)
    priority = Column(String(10), nullable=False)
    queue = Column(String(100), nullable=False)
    summary = Column(Text, nullable=False)
    confidence = Column(Numeric(4, 3), nullable=False)
    escalate = Column(Boolean, default=False)
    processed_at = Column(DateTime(timezone=True), default=datetime.utcnow)
    model_version = Column(String(50))
    reasoning = Column(Text)

    # Relationships
    ticket = relationship("TicketORM", back_populates="triage_results")

    __table_args__ = (
        Index("idx_triage_ticket", "ticket_id"),
        Index("idx_triage_queue", "queue", "priority", "processed_at"),
        Index("idx_triage_escalate", "escalate"),
    )


class AuditLogORM(Base):
    """Audit log for tracking triage operations."""
    __tablename__ = "triage_audit_log"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid4)
    ticket_id = Column(UUID(as_uuid=True), ForeignKey("tickets.id"))
    action = Column(String(100), nullable=False)
    old_values = Column(Text)  # JSON
    new_values = Column(Text)  # JSON
    performed_by = Column(String(255))
    performed_at = Column(DateTime(timezone=True), default=datetime.utcnow)
