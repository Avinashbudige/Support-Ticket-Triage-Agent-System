# Support Ticket Triage Agent - Low-Level Design

A production-ready AI-powered support ticket classification and routing system using LangGraph and LLMs.

## Architecture Overview

- **Domain-Driven Design**: Clear separation between domain models, application logic, and infrastructure
- **Async/Await**: Full async support for high-concurrency scenarios
- **LangGraph State Machine**: Structured multi-step triage workflow with checkpointing
- **Confidence-Based Routing**: Automatic escalation for low-confidence predictions
- **Event-Driven**: Publishes domain events for downstream consumers

## Project Structure

```
.
├── models/
│   ├── domain.py          # Pydantic domain models
│   ├── orm.py             # SQLAlchemy ORM models
│   └── database.py        # Database session management
├── repositories/
│   └── ticket_repository.py  # Data access layer
├── services/
│   ├── llm_client.py      # LLM wrapper with prompt templates
│   ├── triage_service.py  # Business logic orchestration
│   ├── confidence_handler.py  # Confidence evaluation
│   └── event_publisher.py # Event publishing
├── agents/
│   └── triage_agent.py    # LangGraph agent implementation
├── api/
│   ├── dependencies.py    # FastAPI dependency injection
│   └── routes.py          # API endpoints
├── config/
│   └── settings.py        # Configuration management
├── tests/
│   └── test_*.py          # Test suite
├── main.py                # FastAPI application
├── docker-compose.yml     # Container orchestration
└── requirements.txt       # Python dependencies
```

## Quick Start

```bash
# Install dependencies
pip install -r requirements.txt

# Set environment variables
export OPENAI_API_KEY="your-key"
export DATABASE_URL="postgresql+asyncpg://user:pass@localhost/triage"

# Run migrations
alembic upgrade head

# Start server
uvicorn main:app --reload

# Or with Docker
docker-compose up -d
```

## API Usage

```bash
# Triage a ticket
curl -X POST http://localhost:8000/triage-ticket \
  -H "Content-Type: application/json" \
  -d '{
    "ticket_id": "TCK-1001",
    "customer_name": "Rahul",
    "customer_tier": "enterprise",
    "ticket_text": "Payment failed and money was deducted.",
    "channel": "email",
    "created_at": "2026-06-11T12:30:00Z"
  }'

# Get ticket status
curl http://localhost:8000/tickets/TCK-1001
```

## Key Features

- ✅ Multi-stage AI classification pipeline
- ✅ Priority assignment based on customer tier and urgency
- ✅ Automatic queue routing with confidence scoring
- ✅ Human escalation for ambiguous cases
- ✅ Comprehensive audit logging
- ✅ Retry and fallback mechanisms
- ✅ Health checks and monitoring
