"""Repository pattern for ticket persistence."""
from abc import ABC, abstractmethod
from typing import Optional
from uuid import UUID
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
from models.domain import Ticket, TriageResult
from models.orm import TicketORM, TriageResultORM


class TicketRepository(ABC):
    """Abstract repository for ticket persistence."""

    @abstractmethod
    async def save_ticket(self, ticket: Ticket) -> UUID:
        pass

    @abstractmethod
    async def get_ticket(self, ticket_id: str) -> Optional[Ticket]:
        pass

    @abstractmethod
    async def save_triage_result(self, result: TriageResult) -> UUID:
        pass

    @abstractmethod
    async def get_triage_result(self, triage_id: UUID) -> Optional[TriageResult]:
        pass


class PostgresTicketRepository(TicketRepository):
    """PostgreSQL implementation of ticket repository."""

    def __init__(self, session: AsyncSession):
        self._session = session

    async def save_ticket(self, ticket: Ticket) -> UUID:
        """Persist a new ticket."""
        orm_ticket = TicketORM(
            ticket_id=ticket.ticket_id,
            customer_name=ticket.customer_name,
            customer_tier=ticket.customer_tier.value,
            ticket_text=ticket.ticket_text,
            channel=ticket.channel.value,
            created_at=ticket.created_at
        )
        self._session.add(orm_ticket)
        await self._session.flush()
        return orm_ticket.id

    async def get_ticket(self, ticket_id: str) -> Optional[Ticket]:
        """Retrieve ticket by ID."""
        result = await self._session.execute(
            select(TicketORM).where(TicketORM.ticket_id == ticket_id)
        )
        orm = result.scalar_one_or_none()
        return Ticket.model_validate(orm) if orm else None

    async def save_triage_result(self, result: TriageResult) -> UUID:
        """Persist triage result."""
        orm_result = TriageResultORM(
            ticket_id=result.ticket_id,
            category=result.category.value,
            priority=result.priority.value,
            queue=result.queue,
            summary=result.summary,
            confidence=result.confidence,
            escalate=result.escalate,
            model_version=result.model_version,
            reasoning=result.reasoning
        )
        self._session.add(orm_result)
        await self._session.flush()
        return orm_result.id

    async def get_triage_result(self, triage_id: UUID) -> Optional[TriageResult]:
        """Retrieve triage result by ID."""
        result = await self._session.execute(
            select(TriageResultORM).where(TriageResultORM.id == triage_id)
        )
        orm = result.scalar_one_or_none()
        return TriageResult.model_validate(orm) if orm else None
