# Design Document: Support Ticket Triage Agent

## Overview

The Support Ticket Triage Agent is an AI-powered microservice that automates support ticket classification, prioritization, and routing using LLMs and a structured multi-stage workflow. Built with FastAPI and LangGraph, the system processes incoming support tickets through a four-stage pipeline: (1) classify tickets into categories, (2) assign priority based on customer tier and urgency, (3) route to appropriate support queues, and (4) generate concise summaries. The system uses confidence scoring to identify ambiguous cases for human escalation, ensuring high-confidence automation while maintaining quality control. The architecture follows Domain-Driven Design principles with clear separation between domain logic, application services, and infrastructure concerns, enabling testability, maintainability, and horizontal scalability.

## Architecture

The system follows a layered architecture with Domain-Driven Design principles, separating concerns across domain models, application services, infrastructure, and API layers. The core triage workflow is orchestrated by LangGraph as a state machine, coordinating LLM interactions, confidence evaluation, and routing decisions.

```mermaid
graph TB
    subgraph "API Layer"
        API[FastAPI REST API]
        DI[Dependency Injection]
        MW[Middleware: Auth, CORS, Logging]
    end
    
    subgraph "Application Layer"
        TS[Triage Service]
        CH[Confidence Handler]
        EP[Event Publisher]
    end
    
    subgraph "Agent Layer"
        TA[LangGraph Triage Agent]
        LLM[LLM Client<br/>OpenAI GPT-4o-mini]
    end
    
    subgraph "Domain Layer"
        DM[Domain Models<br/>Ticket, TriageResult]
        BL[Business Logic<br/>Validation Rules]
    end
    
    subgraph "Infrastructure Layer"
        REPO[Ticket Repository]
        ORM[SQLAlchemy ORM]
        CACHE[Redis Cache]
    end
    
    subgraph "Data Layer"
        PG[(PostgreSQL)]
        RD[(Redis)]
    end
    
    API --> TS
    DI --> TS
    MW --> API
    TS --> TA
    TS --> CH
    TS --> EP
    TA --> LLM
    TA --> DM
    TS --> REPO
    REPO --> ORM
    REPO --> CACHE
    ORM --> PG
    CACHE --> RD
```

### Deployment Architecture

```mermaid
graph LR
    subgraph "External"
        CLIENT[Support Staff/<br/>Customer Portal]
        LB[Load Balancer]
    end
    
    subgraph "Application Tier"
        API1[FastAPI Instance 1]
        API2[FastAPI Instance 2]
        API3[FastAPI Instance N]
    end
    
    subgraph "Data Tier"
        PG[(PostgreSQL<br/>Primary)]
        PGRO[(PostgreSQL<br/>Read Replica)]
        REDIS[(Redis<br/>Cache/Queue)]
    end
    
    subgraph "Observability"
        PROM[Prometheus]
        GRAF[Grafana]
        LOG[Centralized Logging]
    end
    
    CLIENT --> LB
    LB --> API1
    LB --> API2
    LB --> API3
    API1 --> PG
    API2 --> PG
    API3 --> PG
    API1 --> PGRO
    API2 --> PGRO
    API3 --> PGRO
    API1 --> REDIS
    API2 --> REDIS
    API3 --> REDIS
    API1 --> PROM
    API2 --> PROM
    API3 --> PROM
    PROM --> GRAF
    API1 --> LOG
    API2 --> LOG
    API3 --> LOG
```


## Sequence Diagrams

### Main Triage Workflow

```mermaid
sequenceDiagram
    participant Client
    participant API as FastAPI
    participant Service as TriageService
    participant Agent as LangGraphAgent
    participant LLM as OpenAI GPT-4o-mini
    participant ConfHand as ConfidenceHandler
    participant Repo as TicketRepository
    participant DB as PostgreSQL
    participant Cache as Redis

    Client->>API: POST /triage-ticket
    API->>Service: triage_ticket(ticket_data)
    Service->>Repo: save_ticket(ticket)
    Repo->>DB: INSERT ticket
    DB-->>Repo: ticket_uuid
    
    Service->>Cache: check_cache(ticket_id)
    Cache-->>Service: cache_miss
    
    Service->>Agent: execute_triage(ticket)
    
    Agent->>LLM: classify(ticket_text)
    LLM-->>Agent: {category, confidence, reasoning}
    
    Agent->>LLM: prioritize(category, tier, text)
    LLM-->>Agent: {priority, confidence, escalate}
    
    Agent->>Agent: route_to_queue(category, priority)
    
    Agent->>LLM: summarize(ticket_text)
    LLM-->>Agent: summary
    
    Agent-->>Service: triage_result
    
    Service->>ConfHand: evaluate(result)
    ConfHand-->>Service: {confidence_level, action}
    
    Service->>Repo: save_triage_result(result)
    Repo->>DB: INSERT triage_result
    
    Service->>Cache: cache_result(ticket_id, result)
    
    Service-->>API: triage_response
    API-->>Client: 200 OK {triage_result}
```


### LangGraph State Machine Flow

```mermaid
stateDiagram-v2
    [*] --> Received: Ticket arrives
    Received --> Classifying: Start triage
    Classifying --> Prioritizing: Category assigned
    Prioritizing --> Routing: Priority assigned
    Routing --> Summarizing: Queue assigned
    Summarizing --> ConfidenceCheck: Summary generated
    ConfidenceCheck --> AutoRouted: High confidence
    ConfidenceCheck --> Escalated: Low confidence
    AutoRouted --> [*]: Complete
    Escalated --> HumanReview: Manual queue
    HumanReview --> [*]: Complete
```

### Error Handling Flow

```mermaid
sequenceDiagram
    participant Service
    participant Agent
    participant LLM
    participant CircuitBreaker
    participant FallbackQueue

    Service->>Agent: execute_triage(ticket)
    Agent->>LLM: classify(ticket)
    
    alt LLM Success
        LLM-->>Agent: classification
    else LLM Timeout
        LLM--xAgent: timeout_error
        Agent->>CircuitBreaker: check_state()
        CircuitBreaker-->>Agent: open
        Agent->>Agent: retry_with_backoff()
        Agent->>LLM: classify(ticket) [retry]
        LLM-->>Agent: classification
    else LLM Rate Limited
        LLM--xAgent: rate_limit_error
        Agent->>Agent: exponential_backoff()
        Agent->>LLM: classify(ticket) [retry]
    else All Retries Failed
        Agent->>FallbackQueue: route_to_manual_review()
        Agent-->>Service: {escalate: true, reason: "llm_failure"}
    end
```


## Components and Interfaces

### Component 1: FastAPI Application (API Layer)

**Purpose**: HTTP REST API gateway that handles incoming triage requests, authentication, request validation, and response formatting.

**Interface**:
```python
from fastapi import FastAPI, Depends, HTTPException
from typing import Dict, Any

class TriageAPI:
    """FastAPI application with REST endpoints."""
    
    async def triage_ticket(
        self,
        ticket_data: TicketCreateRequest,
        service: TriageService = Depends(get_triage_service)
    ) -> TriageResponse:
        """
        Triage a support ticket through AI classification pipeline.
        
        Args:
            ticket_data: Incoming ticket information
            service: Injected triage service
            
        Returns:
            TriageResponse with classification, priority, queue, summary
            
        Raises:
            HTTPException: 400 for validation errors, 500 for processing errors
        """
        pass
    
    async def get_ticket_status(
        self,
        ticket_id: str,
        repo: TicketRepository = Depends(get_repository)
    ) -> TicketStatusResponse:
        """Retrieve triage status for a ticket."""
        pass
    
    async def health_check(self) -> Dict[str, str]:
        """Health check endpoint for load balancers."""
        pass
```

**Responsibilities**:
- Request validation using Pydantic models
- Dependency injection for services and repositories
- Error handling and HTTP status code mapping
- CORS, authentication middleware
- OpenAPI documentation generation


### Component 2: Triage Service (Application Layer)

**Purpose**: Orchestrates the triage workflow by coordinating agent execution, confidence evaluation, persistence, and event publishing.

**Interface**:
```python
from typing import Dict, Any
from models.domain import Ticket, TriageResult

class TriageService:
    """Business logic orchestration for ticket triage."""
    
    def __init__(
        self,
        agent: TriageAgent,
        repository: TicketRepository,
        confidence_handler: ConfidenceHandler,
        event_publisher: EventPublisher,
        cache_client: CacheClient
    ):
        self._agent = agent
        self._repo = repository
        self._confidence = confidence_handler
        self._events = event_publisher
        self._cache = cache_client
    
    async def triage_ticket(self, ticket_data: Dict[str, Any]) -> TriageResult:
        """
        Execute complete triage workflow.
        
        Preconditions:
        - ticket_data contains all required fields
        - ticket_data.ticket_text length >= 10 chars
        - ticket_data.customer_tier in valid enum values
        
        Postconditions:
        - Returns TriageResult with confidence score
        - Ticket and result persisted to database
        - Event published to message queue
        - Result cached in Redis
        
        Args:
            ticket_data: Raw ticket information
            
        Returns:
            TriageResult with classification and routing
        """
        pass
    
    async def get_ticket_with_triage(self, ticket_id: str) -> Dict[str, Any]:
        """Retrieve ticket and its triage result."""
        pass
```

**Responsibilities**:
- Validate and transform input data to domain models
- Invoke LangGraph agent for AI processing
- Apply confidence-based routing rules
- Persist tickets and triage results
- Publish domain events
- Manage caching for performance


### Component 3: LangGraph Triage Agent (Agent Layer)

**Purpose**: Implements the multi-stage triage state machine using LangGraph, coordinating LLM calls for classification, prioritization, routing, and summarization.

**Interface**:
```python
from langgraph.graph import StateGraph, END
from typing import TypedDict, Annotated
from models.domain import Ticket, Category, Priority

class TriageState(TypedDict):
    """State passed through LangGraph workflow."""
    ticket: Ticket
    category: Optional[Category]
    priority: Optional[Priority]
    queue: Optional[str]
    summary: Optional[str]
    confidence: float
    reasoning: str
    escalate: bool

class TriageAgent:
    """LangGraph-based agent for multi-stage triage."""
    
    def __init__(self, llm_client: LLMClient, config: AgentConfig):
        self._llm = llm_client
        self._config = config
        self._graph = self._build_graph()
    
    def _build_graph(self) -> StateGraph:
        """
        Construct LangGraph state machine.
        
        Returns:
            StateGraph with nodes: classify -> prioritize -> route -> summarize
        """
        pass
    
    async def classify_node(self, state: TriageState) -> TriageState:
        """
        Classification stage.
        
        Preconditions:
        - state.ticket is valid
        - LLM client is initialized
        
        Postconditions:
        - state.category is assigned
        - state.confidence reflects classification confidence
        - state.reasoning contains explanation
        """
        pass
    
    async def prioritize_node(self, state: TriageState) -> TriageState:
        """Priority assignment stage."""
        pass
    
    async def route_node(self, state: TriageState) -> TriageState:
        """Queue routing stage."""
        pass
    
    async def summarize_node(self, state: TriageState) -> TriageState:
        """Summary generation stage."""
        pass
    
    async def execute(self, ticket: Ticket) -> TriageState:
        """
        Run complete triage workflow.
        
        Preconditions:
        - ticket is validated
        
        Postconditions:
        - All triage fields populated
        - Escalation flag set based on confidence
        
        Returns:
            Final TriageState with all fields populated
        """
        pass
```

**Responsibilities**:
- Define and execute LangGraph state machine
- Coordinate LLM interactions for each stage
- Manage state transitions between nodes
- Handle checkpointing for workflow recovery
- Apply business rules for routing and escalation


### Component 4: LLM Client (Infrastructure Layer)

**Purpose**: Wrapper around LangChain and OpenAI API with prompt engineering, structured output parsing, and retry logic.

**Interface**:
```python
from typing import Dict, Any
from langchain_openai import ChatOpenAI
from langchain_core.prompts import ChatPromptTemplate

class LLMClient:
    """LLM wrapper with prompt templates and structured parsing."""
    
    def __init__(self, config: LLMConfig):
        self.config = config
        self.llm = ChatOpenAI(
            model=config.model,
            temperature=config.temperature,
            max_tokens=config.max_tokens,
            timeout=config.timeout
        )
    
    async def classify(self, ticket: Dict[str, Any]) -> Dict[str, Any]:
        """
        Classify ticket into category.
        
        Preconditions:
        - ticket contains customer_name, customer_tier, ticket_text
        - LLM API key is configured
        
        Postconditions:
        - Returns dict with category, confidence, reasoning
        - confidence is float between 0.0 and 1.0
        - category is one of valid Category enum values
        
        Returns:
            {category: str, confidence: float, reasoning: str}
        
        Raises:
            LLMTimeoutError: API call exceeds timeout
            LLMRateLimitError: Rate limit exceeded
        """
        pass
    
    async def prioritize(self, ticket: Dict[str, Any], category: str) -> Dict[str, Any]:
        """
        Assign priority.
        
        Returns:
            {priority: str, escalate: bool, confidence: float, reasoning: str}
        """
        pass
    
    async def summarize(self, ticket_text: str) -> str:
        """
        Generate 1-sentence summary.
        
        Postconditions:
        - Returns string with max 20 words
        - Summary captures core issue
        """
        pass
```

**Responsibilities**:
- Manage OpenAI API interactions
- Prompt engineering for each triage stage
- JSON output parsing and validation
- Retry logic with exponential backoff
- Circuit breaker pattern for failure handling
- Token usage tracking and rate limiting


### Component 5: Confidence Handler (Application Layer)

**Purpose**: Evaluates triage confidence scores and determines escalation actions based on configurable thresholds.

**Interface**:
```python
from models.domain import TriageResult, ConfidenceLevel

class ConfidenceHandler:
    """Confidence evaluation and escalation logic."""
    
    def __init__(self, config: ConfidenceConfig):
        self._high_threshold = config.high_threshold  # 0.9
        self._medium_threshold = config.medium_threshold  # 0.7
    
    def evaluate(self, result: TriageResult) -> Dict[str, Any]:
        """
        Evaluate confidence and determine action.
        
        Preconditions:
        - result.confidence is between 0.0 and 1.0
        
        Postconditions:
        - Returns confidence_level: high/medium/low
        - Returns action: auto_route or escalate
        - If confidence < medium_threshold, action is escalate
        
        Returns:
            {
                confidence_level: str,
                action: str,
                reason: Optional[str]
            }
        """
        pass
    
    def should_escalate(self, confidence: float, category: str) -> bool:
        """
        Determine if ticket requires human review.
        
        Postconditions:
        - Returns True if confidence < medium_threshold
        - Returns True if category is high-risk (billing + enterprise)
        """
        pass
```

**Responsibilities**:
- Calculate confidence levels (high/medium/low)
- Apply escalation rules based on thresholds
- Identify high-risk categories requiring human review
- Provide reasoning for escalation decisions


### Component 6: Ticket Repository (Infrastructure Layer)

**Purpose**: Data access layer implementing repository pattern for ticket and triage result persistence with async database operations.

**Interface**:
```python
from abc import ABC, abstractmethod
from typing import Optional, List
from uuid import UUID
from models.domain import Ticket, TriageResult

class TicketRepository(ABC):
    """Abstract repository for ticket persistence."""
    
    @abstractmethod
    async def save_ticket(self, ticket: Ticket) -> UUID:
        """
        Persist new ticket.
        
        Preconditions:
        - ticket is validated
        - ticket.ticket_id is unique
        
        Postconditions:
        - Ticket stored in database
        - Returns UUID primary key
        
        Raises:
            DuplicateTicketError: ticket_id already exists
        """
        pass
    
    @abstractmethod
    async def get_ticket(self, ticket_id: str) -> Optional[Ticket]:
        """Retrieve ticket by ID."""
        pass
    
    @abstractmethod
    async def save_triage_result(self, result: TriageResult) -> UUID:
        """
        Persist triage result.
        
        Preconditions:
        - result.ticket_id references existing ticket
        
        Postconditions:
        - Result stored with foreign key to ticket
        - Indexes updated for queue + priority queries
        """
        pass
    
    @abstractmethod
    async def get_tickets_by_queue(
        self, 
        queue: str, 
        priority: Optional[str] = None,
        limit: int = 50
    ) -> List[Ticket]:
        """Query tickets by queue and priority."""
        pass

class PostgresTicketRepository(TicketRepository):
    """PostgreSQL implementation with SQLAlchemy."""
    
    def __init__(self, session: AsyncSession):
        self._session = session
```

**Responsibilities**:
- CRUD operations for tickets and triage results
- Transaction management
- Query optimization with indexes
- ORM mapping between domain models and database schema
- Connection pooling and session management


### Component 7: Cache Client (Infrastructure Layer)

**Purpose**: Redis wrapper for caching triage results and reducing database load for frequently accessed tickets.

**Interface**:
```python
from typing import Optional
import json
from redis.asyncio import Redis

class CacheClient:
    """Redis cache wrapper for triage results."""
    
    def __init__(self, redis: Redis, ttl: int = 3600):
        self._redis = redis
        self._ttl = ttl
    
    async def get_triage_result(self, ticket_id: str) -> Optional[Dict[str, Any]]:
        """
        Retrieve cached triage result.
        
        Returns:
            Cached result dict or None if cache miss
        """
        pass
    
    async def set_triage_result(self, ticket_id: str, result: Dict[str, Any]) -> None:
        """
        Cache triage result with TTL.
        
        Preconditions:
        - result is JSON serializable
        
        Postconditions:
        - Result cached with key: triage:{ticket_id}
        - TTL set to configured value (default 1 hour)
        """
        pass
    
    async def invalidate(self, ticket_id: str) -> None:
        """Remove ticket from cache."""
        pass
```

**Responsibilities**:
- Cache triage results to reduce database queries
- Set appropriate TTL for cache entries
- Handle cache invalidation on updates
- Serialize/deserialize domain objects to JSON


## Data Models

### Model 1: Ticket (Domain Entity)

```python
from datetime import datetime
from enum import Enum
from pydantic import BaseModel, Field

class CustomerTier(str, Enum):
    FREE = "free"
    PRO = "pro"
    ENTERPRISE = "enterprise"

class Channel(str, Enum):
    EMAIL = "email"
    CHAT = "chat"
    PHONE = "phone"
    WEB = "web"

class Ticket(BaseModel):
    """Core domain entity representing a support ticket."""
    ticket_id: str = Field(..., pattern=r"^TCK-\d+$")
    customer_name: str = Field(..., min_length=1, max_length=255)
    customer_tier: CustomerTier
    ticket_text: str = Field(..., min_length=10, max_length=5000)
    channel: Channel
    created_at: datetime
```

**Validation Rules**:
- ticket_id must match pattern TCK-{digits}
- ticket_text minimum 10 characters, maximum 5000
- customer_tier must be valid enum value
- created_at must be valid ISO datetime

### Model 2: TriageResult (Domain Entity)

```python
from uuid import UUID, uuid4

class Priority(str, Enum):
    P1 = "P1"  # Critical
    P2 = "P2"  # High
    P3 = "P3"  # Medium
    P4 = "P4"  # Low

class Category(str, Enum):
    BILLING = "billing"
    TECHNICAL = "technical"
    ACCOUNT = "account"
    FEATURE = "feature_request"
    BUG = "bug"
    GENERAL = "general"

class TriageResult(BaseModel):
    """Output of triage process with classification and routing."""
    triage_id: UUID = Field(default_factory=uuid4)
    ticket_id: str
    category: Category
    priority: Priority
    queue: str
    summary: str = Field(..., max_length=200)
    confidence: float = Field(..., ge=0.0, le=1.0)
    escalate: bool
    confidence_level: str  # high/medium/low
    action: str  # auto_route/escalate
    reasoning: str
    processed_at: datetime = Field(default_factory=datetime.utcnow)
    model_version: str = "gpt-4o-mini-v1"
```

**Validation Rules**:
- confidence must be between 0.0 and 1.0
- summary maximum 200 characters
- queue derived from category (e.g., billing -> billing_support)
- escalate=True if confidence < threshold or high-risk category


### Model 3: Database Schema (ORM)

```python
from sqlalchemy import Column, String, Text, DateTime, Boolean, Numeric, ForeignKey, Index
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import declarative_base, relationship

Base = declarative_base()

class TicketORM(Base):
    __tablename__ = "tickets"
    
    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid4)
    ticket_id = Column(String(50), unique=True, nullable=False)
    customer_name = Column(String(255), nullable=False)
    customer_tier = Column(String(50), nullable=False)
    ticket_text = Column(Text, nullable=False)
    channel = Column(String(50), nullable=False)
    created_at = Column(DateTime(timezone=True), nullable=False)
    received_at = Column(DateTime(timezone=True), default=datetime.utcnow)
    
    triage_results = relationship("TriageResultORM", back_populates="ticket")
    
    __table_args__ = (
        Index("idx_tickets_ticket_id", "ticket_id"),
        Index("idx_tickets_customer_tier", "customer_tier"),
    )

class TriageResultORM(Base):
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
    
    ticket = relationship("TicketORM", back_populates="triage_results")
    
    __table_args__ = (
        Index("idx_triage_ticket", "ticket_id"),
        Index("idx_triage_queue", "queue", "priority", "processed_at"),
        Index("idx_triage_escalate", "escalate"),
    )
```

**Indexing Strategy**:
- ticket_id for fast lookup by business key
- (queue, priority, processed_at) composite index for queue queries
- escalate flag for filtering escalated tickets
- customer_tier for tier-based analytics


## Algorithmic Pseudocode

### Main Triage Algorithm

```python
async def triage_ticket(ticket_data: Dict[str, Any]) -> TriageResult:
    """
    Complete triage workflow with caching, agent execution, and persistence.
    
    INPUT: ticket_data containing ticket_id, customer_name, customer_tier, 
           ticket_text, channel, created_at
    OUTPUT: TriageResult with classification, priority, queue, summary
    
    Preconditions:
    - ticket_data is validated against TicketCreateRequest schema
    - ticket_data.ticket_text.length >= 10
    - ticket_data.customer_tier in [free, pro, enterprise]
    - LLM API client is initialized and API key is valid
    
    Postconditions:
    - Ticket persisted in database
    - TriageResult persisted with foreign key to ticket
    - Result cached in Redis with TTL
    - Domain event published to event bus
    - Returns TriageResult with confidence >= 0.0 and <= 1.0
    """
    
    # Step 1: Validate and create domain model
    ticket = Ticket.model_validate(ticket_data)
    
    # Step 2: Check cache for existing result
    cached = await cache.get_triage_result(ticket.ticket_id)
    if cached is not None:
        return TriageResult.model_validate(cached)
    
    # Step 3: Persist ticket (idempotent)
    try:
        ticket_uuid = await repository.save_ticket(ticket)
    except DuplicateTicketError:
        existing = await repository.get_ticket(ticket.ticket_id)
        ticket_uuid = existing.id
    
    # Step 4: Execute LangGraph agent workflow
    try:
        triage_state = await agent.execute(ticket)
    except LLMError as e:
        # Fallback: escalate to manual review
        triage_state = create_fallback_state(ticket, error=str(e))
        triage_state.escalate = True
        triage_state.reasoning = f"LLM failure: {e}"
    
    # Step 5: Evaluate confidence and determine action
    confidence_result = confidence_handler.evaluate(triage_state)
    
    # Step 6: Build triage result
    result = TriageResult(
        ticket_id=ticket.ticket_id,
        category=triage_state.category,
        priority=triage_state.priority,
        queue=triage_state.queue,
        summary=triage_state.summary,
        confidence=triage_state.confidence,
        escalate=triage_state.escalate or confidence_result["action"] == "escalate",
        confidence_level=confidence_result["confidence_level"],
        action=confidence_result["action"],
        reasoning=triage_state.reasoning
    )
    
    # Step 7: Persist triage result
    await repository.save_triage_result(result)
    
    # Step 8: Cache result
    await cache.set_triage_result(ticket.ticket_id, result.model_dump())
    
    # Step 9: Publish domain event
    await event_publisher.publish(TicketTriagedEvent(result))
    
    return result
```


### LangGraph Agent Execution Algorithm

```python
async def execute_langgraph_agent(ticket: Ticket) -> TriageState:
    """
    Execute multi-stage LangGraph state machine for ticket triage.
    
    INPUT: ticket (validated Ticket domain object)
    OUTPUT: TriageState with all fields populated
    
    Preconditions:
    - ticket is validated
    - LLM client is initialized
    - State graph is built
    
    Postconditions:
    - state.category is assigned from LLM classification
    - state.priority is assigned based on tier + urgency
    - state.queue is derived from category
    - state.summary is 1-sentence description
    - state.confidence reflects classification certainty
    - state.escalate is True if confidence < threshold
    
    Loop Invariants (for retry loops):
    - retry_count <= max_retries
    - Each retry uses exponential backoff
    """
    
    # Initialize state
    state = TriageState(
        ticket=ticket,
        category=None,
        priority=None,
        queue=None,
        summary=None,
        confidence=0.0,
        reasoning="",
        escalate=False
    )
    
    # Node 1: Classification
    max_retries = 3
    retry_count = 0
    
    while retry_count < max_retries:
        try:
            classification = await llm_client.classify({
                "customer_name": ticket.customer_name,
                "customer_tier": ticket.customer_tier.value,
                "ticket_text": ticket.ticket_text
            })
            
            state.category = Category(classification["category"])
            state.confidence = classification["confidence"]
            state.reasoning = classification["reasoning"]
            break
            
        except (LLMTimeoutError, LLMRateLimitError) as e:
            retry_count += 1
            if retry_count >= max_retries:
                raise TriageError(f"Classification failed after {max_retries} retries")
            
            await asyncio.sleep(2 ** retry_count)  # Exponential backoff
    
    # Node 2: Prioritization
    priority_result = await llm_client.prioritize({
        "category": state.category.value,
        "customer_tier": ticket.customer_tier.value,
        "ticket_text": ticket.ticket_text
    })
    
    state.priority = Priority(priority_result["priority"])
    state.escalate = priority_result.get("escalate", False)
    
    # Update confidence (weighted average)
    state.confidence = (state.confidence + priority_result["confidence"]) / 2
    
    # Node 3: Queue Routing (deterministic)
    state.queue = route_to_queue(state.category, state.priority)
    
    # Node 4: Summarization
    state.summary = await llm_client.summarize(ticket.ticket_text)
    
    return state
```


### Queue Routing Algorithm

```python
def route_to_queue(category: Category, priority: Priority) -> str:
    """
    Deterministic queue assignment based on category and priority.
    
    INPUT: category (Category enum), priority (Priority enum)
    OUTPUT: queue (string identifier for support queue)
    
    Preconditions:
    - category is valid Category enum value
    - priority is valid Priority enum value
    
    Postconditions:
    - Returns queue name as string
    - High priority tickets routed to dedicated queues
    - P1 tickets always routed to priority queue
    """
    
    # P1 critical tickets go to priority queue regardless of category
    if priority == Priority.P1:
        return "priority_queue"
    
    # Category-specific routing
    queue_mapping = {
        Category.BILLING: "billing_support",
        Category.TECHNICAL: "tech_support",
        Category.ACCOUNT: "account_support",
        Category.FEATURE: "product_queue",
        Category.BUG: "engineering_queue",
        Category.GENERAL: "general_support"
    }
    
    base_queue = queue_mapping[category]
    
    # P2 tickets get priority suffix
    if priority == Priority.P2:
        return f"{base_queue}_priority"
    
    return base_queue
```

### Confidence Evaluation Algorithm

```python
def evaluate_confidence(result: TriageResult) -> Dict[str, Any]:
    """
    Evaluate confidence level and determine escalation action.
    
    INPUT: result (TriageResult with confidence score)
    OUTPUT: dict with confidence_level and action
    
    Preconditions:
    - result.confidence is float between 0.0 and 1.0
    
    Postconditions:
    - confidence_level is "high", "medium", or "low"
    - action is "auto_route" or "escalate"
    - If confidence < 0.7, action is "escalate"
    - If category is BILLING and tier is ENTERPRISE, recommend escalation
    """
    
    confidence = result.confidence
    
    # Determine confidence level
    if confidence >= 0.9:
        confidence_level = "high"
    elif confidence >= 0.7:
        confidence_level = "medium"
    else:
        confidence_level = "low"
    
    # Determine action
    if confidence < 0.7:
        action = "escalate"
        reason = "Low confidence classification"
    elif result.category == Category.BILLING and result.ticket.customer_tier == CustomerTier.ENTERPRISE:
        action = "escalate"
        reason = "High-risk category for enterprise customer"
    else:
        action = "auto_route"
        reason = None
    
    return {
        "confidence_level": confidence_level,
        "action": action,
        "reason": reason
    }
```


## Key Functions with Formal Specifications

### Function 1: classify_ticket()

```python
async def classify_ticket(ticket: Ticket) -> ClassificationResult:
    """
    Classify support ticket into category using LLM.
    
    Args:
        ticket: Validated ticket domain object
        
    Returns:
        ClassificationResult with category, confidence, reasoning
    """
    pass
```

**Preconditions:**
- ticket is validated Ticket object
- ticket.ticket_text length >= 10 characters
- LLM client is initialized with valid API key
- Rate limits are not exceeded

**Postconditions:**
- Returns ClassificationResult with category in valid Category enum values
- confidence is float between 0.0 and 1.0
- reasoning contains non-empty explanation string
- If LLM fails, raises LLMError with retry information
- No side effects on input ticket object

**Loop Invariants:** N/A (async operation, no explicit loops in signature)

### Function 2: assign_priority()

```python
async def assign_priority(
    category: Category, 
    customer_tier: CustomerTier, 
    ticket_text: str
) -> PriorityResult:
    """
    Assign priority level based on category, tier, and urgency indicators.
    
    Args:
        category: Classified ticket category
        customer_tier: Customer subscription level
        ticket_text: Original ticket text for urgency detection
        
    Returns:
        PriorityResult with priority level and escalation flag
    """
    pass
```

**Preconditions:**
- category is valid Category enum value
- customer_tier is valid CustomerTier enum value
- ticket_text is non-empty string

**Postconditions:**
- Returns PriorityResult with priority in [P1, P2, P3, P4]
- If customer_tier == ENTERPRISE and (category == BILLING or category == TECHNICAL):
  - priority >= P2 (High or Critical)
- If ticket_text contains urgency keywords ("urgent", "critical", "down", "broken"):
  - priority is elevated by one level (capped at P1)
- escalate flag is True if ambiguous or requires human judgment
- confidence reflects prioritization certainty

**Loop Invariants:** N/A


### Function 3: save_with_transaction()

```python
async def save_with_transaction(
    ticket: Ticket, 
    result: TriageResult
) -> Tuple[UUID, UUID]:
    """
    Persist ticket and triage result in atomic transaction.
    
    Args:
        ticket: Ticket domain object
        result: TriageResult domain object
        
    Returns:
        Tuple of (ticket_uuid, result_uuid)
    """
    pass
```

**Preconditions:**
- ticket is validated Ticket object
- result is validated TriageResult object
- result.ticket_id matches ticket.ticket_id
- Database connection is available
- Database session is in valid state

**Postconditions:**
- Both ticket and result are persisted atomically (all or nothing)
- If ticket.ticket_id already exists, returns existing UUID (idempotent)
- result has foreign key reference to ticket
- Database indexes are updated for query optimization
- Returns tuple of UUIDs (ticket_uuid, result_uuid)
- If database error occurs, transaction is rolled back and exception raised

**Loop Invariants:** N/A

### Function 4: retry_with_backoff()

```python
async def retry_with_backoff(
    func: Callable,
    max_retries: int = 3,
    initial_delay: float = 1.0
) -> Any:
    """
    Retry async function with exponential backoff.
    
    Args:
        func: Async function to retry
        max_retries: Maximum retry attempts
        initial_delay: Initial delay in seconds
        
    Returns:
        Result of successful function call
    """
    pass
```

**Preconditions:**
- func is async callable
- max_retries >= 1
- initial_delay > 0.0

**Postconditions:**
- Returns result of func if successful within max_retries attempts
- If all retries exhausted, raises last exception
- Delay between retries follows exponential backoff: initial_delay * (2 ** retry_count)
- Total retries never exceed max_retries

**Loop Invariants:**
- For each retry attempt at index i where 0 <= i < max_retries:
  - retry_count == i
  - delay == initial_delay * (2 ** i)
  - Previous attempts have failed
  - Circuit breaker state is monitored


## Example Usage

### Example 1: Basic Ticket Triage

```python
# Create ticket data
ticket_data = {
    "ticket_id": "TCK-1001",
    "customer_name": "Alice Johnson",
    "customer_tier": "enterprise",
    "ticket_text": "Payment failed but money was deducted from account. Need urgent refund.",
    "channel": "email",
    "created_at": "2024-06-11T12:30:00Z"
}

# Initialize service with dependencies
service = TriageService(
    agent=triage_agent,
    repository=postgres_repo,
    confidence_handler=confidence_handler,
    event_publisher=event_publisher,
    cache_client=cache_client
)

# Execute triage
result = await service.triage_ticket(ticket_data)

# Result example:
# TriageResult(
#     triage_id=UUID('...'),
#     ticket_id='TCK-1001',
#     category=Category.BILLING,
#     priority=Priority.P1,
#     queue='priority_queue',
#     summary='Payment failed with deduction, urgent refund needed',
#     confidence=0.95,
#     escalate=True,  # Enterprise billing always escalated
#     confidence_level='high',
#     action='escalate',
#     reasoning='High-confidence billing issue for enterprise customer',
#     processed_at=datetime.utcnow(),
#     model_version='gpt-4o-mini-v1'
# )
```

### Example 2: Low Confidence Escalation

```python
# Ambiguous ticket
ticket_data = {
    "ticket_id": "TCK-1002",
    "customer_name": "Bob Smith",
    "customer_tier": "free",
    "ticket_text": "Having some issues with the thing.",
    "channel": "chat",
    "created_at": "2024-06-11T14:00:00Z"
}

result = await service.triage_ticket(ticket_data)

# Result example:
# TriageResult(
#     category=Category.GENERAL,
#     priority=Priority.P4,
#     queue='general_support',
#     summary='Customer reports unspecified issues',
#     confidence=0.45,  # Low confidence due to vague description
#     escalate=True,    # Auto-escalated due to low confidence
#     confidence_level='low',
#     action='escalate',
#     reasoning='Vague issue description, unclear category'
# )
```

### Example 3: API Endpoint Usage

```python
from fastapi import FastAPI, Depends
from api.dependencies import get_triage_service

app = FastAPI()

@app.post("/triage-ticket")
async def triage_ticket(
    request: TicketCreateRequest,
    service: TriageService = Depends(get_triage_service)
) -> TriageResponse:
    """Triage a support ticket."""
    result = await service.triage_ticket(request.model_dump())
    return TriageResponse.from_domain(result)

# Usage with curl:
# curl -X POST http://localhost:8000/triage-ticket \
#   -H "Content-Type: application/json" \
#   -d '{"ticket_id": "TCK-1001", "customer_name": "Alice", ...}'
```


### Example 4: LangGraph State Machine Execution

```python
from langgraph.graph import StateGraph, END
from typing import TypedDict

# Define state
class TriageState(TypedDict):
    ticket: Ticket
    category: Optional[Category]
    priority: Optional[Priority]
    queue: Optional[str]
    summary: Optional[str]
    confidence: float
    reasoning: str
    escalate: bool

# Build graph
def build_triage_graph(llm_client: LLMClient) -> StateGraph:
    workflow = StateGraph(TriageState)
    
    # Add nodes
    workflow.add_node("classify", classify_node)
    workflow.add_node("prioritize", prioritize_node)
    workflow.add_node("route", route_node)
    workflow.add_node("summarize", summarize_node)
    
    # Define edges
    workflow.set_entry_point("classify")
    workflow.add_edge("classify", "prioritize")
    workflow.add_edge("prioritize", "route")
    workflow.add_edge("route", "summarize")
    workflow.add_edge("summarize", END)
    
    return workflow.compile()

# Execute workflow
agent = TriageAgent(llm_client, config)
ticket = Ticket.model_validate(ticket_data)
final_state = await agent.execute(ticket)
```

### Example 5: Error Handling with Circuit Breaker

```python
from tenacity import retry, stop_after_attempt, wait_exponential, retry_if_exception_type

class CircuitBreaker:
    def __init__(self, failure_threshold: int = 5, timeout: int = 60):
        self.failure_count = 0
        self.failure_threshold = failure_threshold
        self.timeout = timeout
        self.last_failure_time = None
        self.state = "closed"  # closed, open, half_open
    
    def call(self, func):
        if self.state == "open":
            if time.time() - self.last_failure_time > self.timeout:
                self.state = "half_open"
            else:
                raise CircuitBreakerOpenError("Circuit breaker is open")
        
        try:
            result = func()
            if self.state == "half_open":
                self.state = "closed"
                self.failure_count = 0
            return result
        except Exception as e:
            self.failure_count += 1
            self.last_failure_time = time.time()
            if self.failure_count >= self.failure_threshold:
                self.state = "open"
            raise

# Usage in LLM client
@retry(
    stop=stop_after_attempt(3),
    wait=wait_exponential(multiplier=1, min=1, max=10),
    retry=retry_if_exception_type((LLMTimeoutError, LLMRateLimitError))
)
async def classify_with_retry(ticket: Dict[str, Any]) -> Dict[str, Any]:
    return await circuit_breaker.call(lambda: llm_client.classify(ticket))
```


## Correctness Properties

*A property is a characteristic or behavior that should hold true across all valid executions of a system—essentially, a formal statement about what the system should do. Properties serve as the bridge between human-readable specifications and machine-verifiable correctness guarantees.*

### Property 1: Classification Correctness

*For all* valid tickets, the classification result must assign exactly one category from the valid Category enum.

**Validates: Requirements 1.1**

### Property 2: Confidence Bounds

*For all* confidence scores generated during classification or prioritization, the value must be within the valid range [0.0, 1.0].

**Validates: Requirements 1.2, 2.6**

### Property 3: Priority Ordering

*For all* enterprise customer tickets with category billing or technical, the assigned priority must be P1 or P2.

**Validates: Requirements 2.1, 2.2**

### Property 4: Escalation Consistency

*For all* triage results with confidence score less than 0.7, the escalation flag must be set to true and the action field must be "escalate".

**Validates: Requirements 5.1, 5.6**

### Property 5: Queue Routing Determinism

*For all* category and priority combinations, calling the routing function multiple times with the same inputs must produce identical queue assignments.

**Validates: Requirements 3.9**

### Property 6: Category-Based Queue Mapping

*For all* tickets, the assigned queue must match the deterministic category-to-queue mapping (billing→billing_support, technical→tech_support, etc.), except when priority is P1 which always routes to priority_queue.

**Validates: Requirements 3.1, 3.2, 3.3, 3.4, 3.5, 3.6, 3.7**

### Property 7: Idempotency

*For any* ticket, triaging it multiple times should produce equivalent results for category, priority, and queue (caching correctness).

**Validates: Requirements 6.5, 7.3, 7.4**

### Property 8: Transaction Atomicity

*For all* ticket and triage result pairs, saving them in a transaction must be atomic—either both are persisted or neither is persisted (no partial persistence).

**Validates: Requirements 6.3, 6.4**

### Property 9: Summary Length Constraint

*For all* generated summaries, the length must be at least 10 characters and at most 200 characters.

**Validates: Requirements 4.1, 4.2**

### Property 10: Escalation-Action Consistency

*For all* triage results, when the escalation flag is true, the action field must be "escalate", and when the escalation flag is false, the action field must be "auto_route".

**Validates: Requirements 5.6, 5.7**

### Property 11: Valid Priority Assignment

*For all* tickets, the prioritizer must return a priority value from the valid set {P1, P2, P3, P4}.

**Validates: Requirements 2.5**

### Property 12: Confidence Level Thresholds

*For all* triage results, the confidence level must be correctly assigned based on thresholds: "high" for confidence ≥ 0.9, "medium" for 0.7 ≤ confidence < 0.9, and "low" for confidence < 0.7.

**Validates: Requirements 5.2, 5.3, 5.4**

### Property 13: Enterprise Billing Escalation

*For all* tickets from enterprise customers with billing category, the escalation flag must be set to true regardless of confidence score.

**Validates: Requirements 5.5**

### Property 14: Input Validation Enforcement

*For all* API requests, validation must enforce that ticket_id matches pattern TCK-\\d+, ticket_text length is between 10 and 5000 characters, customer_tier is in {free, pro, enterprise}, and channel is in {email, chat, phone, web}.

**Validates: Requirements 8.8, 8.9, 8.10, 8.11**

### Property 15: Cache Persistence

*For all* triage results generated, the result must be stored in the cache with ticket_id as the key, and subsequent requests for the same ticket_id must retrieve from cache when available.

**Validates: Requirements 7.1, 7.5**

### Property 16: LangGraph State Transitions

*For all* tickets processed through the LangGraph workflow, the state transitions must occur in the sequence classify → prioritize → route → summarize, with each node populating the appropriate state fields.

**Validates: Requirements 14.2, 14.3, 14.4, 14.5, 14.6**


## Error Handling

### Error Scenario 1: LLM API Timeout

**Condition**: OpenAI API call exceeds configured timeout (10 seconds)

**Response**: 
- Catch LLMTimeoutError exception
- Trigger retry logic with exponential backoff (1s, 2s, 4s)
- Maximum 3 retry attempts

**Recovery**:
- If retries succeed: Continue with classification result
- If all retries fail: Escalate ticket to manual review queue with escalate=True
- Log error with ticket_id, timestamp, and error details
- Return fallback TriageResult with category=GENERAL, escalate=True

### Error Scenario 2: LLM Rate Limit Exceeded

**Condition**: OpenAI API returns 429 Too Many Requests

**Response**:
- Catch LLMRateLimitError exception
- Apply exponential backoff with jitter
- Check circuit breaker state

**Recovery**:
- Wait for rate limit window to reset (extract from response headers)
- Retry request after backoff period
- If circuit breaker opens (5 consecutive failures): Route all tickets to manual review
- Circuit breaker half-open after 60 seconds, test with single request

### Error Scenario 3: Database Connection Failure

**Condition**: PostgreSQL connection lost or transaction fails

**Response**:
- Catch SQLAlchemy database exceptions
- Rollback transaction to maintain consistency
- Log error with full stack trace

**Recovery**:
- Return HTTP 503 Service Unavailable to client
- Implement database connection retry with connection pool
- Health check endpoint reports "unhealthy" status
- Client should retry request with backoff


### Error Scenario 4: Invalid Input Data

**Condition**: Client sends malformed ticket data (missing fields, invalid enum values, text too short)

**Response**:
- Pydantic validation raises ValidationError
- FastAPI catches and converts to HTTP 422 Unprocessable Entity
- Return detailed validation error messages in response body

**Recovery**:
- Client receives field-level validation errors
- Client corrects input and resubmits
- No server-side state change occurred

### Error Scenario 5: Redis Cache Unavailable

**Condition**: Redis connection fails or times out

**Response**:
- Catch Redis connection exceptions
- Log warning (cache miss treated as non-critical)
- Continue processing without cache

**Recovery**:
- Fallback to direct database queries
- Performance degraded but service remains operational
- Attempt to reconnect to Redis on next request
- Health check reports "degraded" status

### Error Scenario 6: Duplicate Ticket ID

**Condition**: Client attempts to triage ticket with existing ticket_id

**Response**:
- Repository detects unique constraint violation
- Catch DuplicateTicketError exception

**Recovery**:
- Retrieve existing ticket and triage result from database
- Return cached/existing result (idempotent operation)
- Return HTTP 200 with existing triage data
- Log info-level message (not an error, expected behavior)


## Testing Strategy

### Unit Testing Approach

**Scope**: Test individual components in isolation with mocked dependencies

**Key Test Cases**:

1. **Domain Model Validation**
   - Test Pydantic validators for Ticket and TriageResult
   - Verify enum constraints (CustomerTier, Category, Priority)
   - Test field length constraints (ticket_text min 10, max 5000)
   - Verify ticket_id pattern matching (TCK-\d+)

2. **Repository Layer**
   - Mock SQLAlchemy AsyncSession
   - Test CRUD operations (save_ticket, get_ticket, save_triage_result)
   - Verify ORM mapping between domain models and database schema
   - Test transaction rollback on errors
   - Test query methods (get_tickets_by_queue with pagination)

3. **LLM Client**
   - Mock OpenAI API responses
   - Test prompt template formatting
   - Test JSON output parsing
   - Verify retry logic with exponential backoff
   - Test timeout and rate limit error handling

4. **Confidence Handler**
   - Test confidence level calculation (high >= 0.9, medium >= 0.7, low < 0.7)
   - Test escalation rules based on confidence thresholds
   - Test special escalation rules (enterprise + billing)

5. **Queue Routing Logic**
   - Test deterministic category-to-queue mapping
   - Test P1 priority routing to priority_queue
   - Test P2 suffix application (_priority)

**Coverage Goal**: 90%+ line coverage, 100% branch coverage for business logic


### Property-Based Testing Approach

**Property Test Library**: Hypothesis (Python)

**Strategy**: Generate random valid inputs to verify invariants hold across all possible inputs

**Key Properties to Test**:

1. **Classification Always Returns Valid Category**
   ```python
   @given(ticket=valid_ticket_strategy())
   async def test_classification_valid_category(ticket):
       result = await classify_ticket(ticket)
       assert result.category in Category
   ```

2. **Confidence Bounds Invariant**
   ```python
   @given(ticket=valid_ticket_strategy())
   async def test_confidence_bounds(ticket):
       result = await triage_service.triage_ticket(ticket)
       assert 0.0 <= result.confidence <= 1.0
   ```

3. **Priority Consistency**
   ```python
   @given(
       category=st.sampled_from(Category),
       tier=st.sampled_from(CustomerTier),
       text=st.text(min_size=10, max_size=5000)
   )
   async def test_priority_assignment_consistency(category, tier, text):
       result = await assign_priority(category, tier, text)
       assert result.priority in Priority
   ```

4. **Routing Determinism**
   ```python
   @given(
       category=st.sampled_from(Category),
       priority=st.sampled_from(Priority)
   )
   def test_routing_determinism(category, priority):
       queue1 = route_to_queue(category, priority)
       queue2 = route_to_queue(category, priority)
       assert queue1 == queue2
   ```

5. **Low Confidence Implies Escalation**
   ```python
   @given(ticket=valid_ticket_strategy())
   async def test_low_confidence_escalation(ticket):
       # Mock LLM to return low confidence
       with mock_llm_confidence(0.5):
           result = await triage_service.triage_ticket(ticket)
           if result.confidence < 0.7:
               assert result.escalate is True
   ```

**Hypothesis Configuration**:
- Run 100+ examples per property test
- Use stateful testing for workflow sequences
- Shrink failing examples to minimal reproducible cases


### Integration Testing Approach

**Scope**: Test interactions between components with real or containerized dependencies

**Test Environment**:
- Docker Compose with PostgreSQL, Redis, and API containers
- Test database with migrations applied
- Mock LLM API using pytest-httpx or VCR.py for response recording

**Key Integration Test Scenarios**:

1. **End-to-End Triage Workflow**
   - POST ticket to API endpoint
   - Verify database persistence (ticket + triage_result tables)
   - Verify cache population in Redis
   - Verify response matches expected TriageResult schema
   - Test with real LLM API (limited test cases due to cost)

2. **Database Transaction Integrity**
   - Test successful transaction (both ticket and result saved)
   - Test failed transaction (rollback, neither saved)
   - Test concurrent ticket submissions (race conditions)

3. **Cache Invalidation**
   - First request: cache miss, query database, populate cache
   - Second request: cache hit, skip database
   - Cache expiry: verify TTL behavior after 1 hour

4. **Error Recovery Flows**
   - Simulate database connection failure
   - Simulate Redis unavailability (graceful degradation)
   - Simulate LLM timeout (retry and fallback)

5. **LangGraph State Machine**
   - Test state transitions through all nodes
   - Test checkpoint recovery (pause and resume workflow)
   - Test error handling at each node

**Test Data**:
- Use factories (factory_boy) for generating test tickets
- Seed database with representative ticket samples
- Test edge cases (minimum/maximum text length, all tiers, all categories)


## Performance Considerations

### Latency Requirements

**Target**: < 2 seconds for complete triage processing (P95)

**Breakdown**:
- LLM classification: ~500-800ms (OpenAI API call)
- LLM prioritization: ~400-600ms
- LLM summarization: ~300-500ms
- Database persistence: ~50-100ms
- Redis caching: ~10-20ms
- Total sequential: ~1.3-2.0s

**Optimizations**:

1. **Parallel LLM Calls**
   - Execute classification and summarization in parallel when possible
   - Use asyncio.gather() for concurrent LLM requests
   - Reduce total time by ~30%

2. **Connection Pooling**
   - PostgreSQL: pool_size=20, max_overflow=20
   - Redis: connection pool with 50 connections
   - Reuse connections across requests

3. **Caching Strategy**
   - Cache triage results in Redis (TTL: 1 hour)
   - Cache hit rate target: 40-60% for repeated queries
   - Reduces P95 latency to <100ms for cached results

4. **Database Indexing**
   - Index on ticket_id for O(log n) lookups
   - Composite index (queue, priority, processed_at) for queue queries
   - Avoid full table scans

### Throughput Requirements

**Target**: 1000 requests/second per instance

**Horizontal Scaling**:
- Stateless API design enables horizontal scaling
- Deploy 5-10 instances behind load balancer
- Auto-scaling based on CPU/memory utilization (threshold: 70%)

**Resource Limits**:
- CPU: 2 cores per instance
- Memory: 2GB per instance
- Database connections: 20 per instance (managed by pool)


### Rate Limiting

**OpenAI API Limits**:
- GPT-4o-mini: 10,000 requests/minute (tier-dependent)
- Implement token bucket algorithm for request throttling
- Queue overflow requests with backpressure

**Application-Level Rate Limiting**:
- Per-customer rate limit: 100 requests/minute
- Global rate limit: 5000 requests/minute
- Use Redis for distributed rate limit counters

### Monitoring Metrics

**Key Performance Indicators**:
- Request latency (P50, P95, P99)
- Throughput (requests/second)
- LLM API latency breakdown
- Database query latency
- Cache hit rate
- Error rate by type (LLM timeout, DB error, validation error)

**Alerting Thresholds**:
- P95 latency > 3s: Warning
- Error rate > 5%: Critical
- Cache hit rate < 30%: Warning
- Database connection pool exhaustion: Critical

## Security Considerations

### Authentication & Authorization

**API Authentication**:
- Bearer token authentication (JWT)
- API key validation for service-to-service calls
- Rate limiting per authenticated user/service

**Authorization**:
- Role-based access control (RBAC)
- Support staff: read-only access to triage results
- Admin: full CRUD access
- System service: write access for ticket creation


### Data Privacy & Compliance

**PII Handling**:
- Customer names and ticket text may contain PII
- Encrypt sensitive fields at rest (PostgreSQL pgcrypto)
- TLS 1.3 for data in transit
- Redact PII in logs and monitoring

**GDPR Compliance**:
- Right to deletion: Cascade delete tickets and triage results
- Data retention: 90-day automatic purge of old tickets
- Audit log for all data access (who, when, what)

**LLM Data Privacy**:
- OpenAI API: Use zero-retention policy (opt-out of training)
- Consider self-hosted LLM (Llama 2, Mistral) for sensitive data
- Sanitize ticket text before LLM calls (remove email addresses, phone numbers)

### Input Validation & Injection Prevention

**SQL Injection**:
- Use SQLAlchemy ORM parameterized queries (never raw SQL)
- Validate all user inputs with Pydantic schemas

**Prompt Injection**:
- Sanitize ticket_text to prevent LLM prompt manipulation
- Use structured output format (JSON mode) to prevent output hijacking
- Limit ticket_text to 5000 characters

**API Security**:
- CORS: Whitelist allowed origins
- Rate limiting to prevent DoS attacks
- Request size limits (max 1MB payload)
- Input validation on all endpoints

### Secrets Management

**Environment Variables**:
- OPENAI_API_KEY stored in environment (never hardcoded)
- DATABASE_URL with credentials in secure vault
- Redis password in secrets manager

**Rotation Policy**:
- API keys rotated every 90 days
- Database credentials rotated every 180 days
- Automated rotation using HashiCorp Vault or AWS Secrets Manager


## Dependencies

### Core Framework Dependencies

- **FastAPI** (0.104+): Async web framework for REST API
- **Uvicorn** (0.24+): ASGI server for production deployment
- **Pydantic** (2.5+): Data validation and serialization

### AI/ML Dependencies

- **LangChain** (0.1.0+): LLM orchestration framework
- **LangGraph** (0.0.20+): State machine for multi-stage workflows
- **OpenAI** (1.6+): Official OpenAI API client
- **langchain-openai** (0.0.2+): LangChain integration for OpenAI

### Database Dependencies

- **SQLAlchemy** (2.0+): ORM with async support
- **asyncpg** (0.29+): Async PostgreSQL driver
- **alembic** (1.13+): Database migrations
- **psycopg2-binary** (2.9+): PostgreSQL adapter (for migrations)

### Caching & Messaging

- **redis** (5.0+): Async Redis client
- **aioredis** (deprecated, use redis 5.0+)

### Testing Dependencies

- **pytest** (7.4+): Test framework
- **pytest-asyncio** (0.21+): Async test support
- **pytest-cov** (4.1+): Coverage reporting
- **hypothesis** (6.92+): Property-based testing
- **factory-boy** (3.3+): Test data factories
- **pytest-httpx** (0.27+): Mock HTTP requests
- **faker** (20.1+): Generate fake data for tests

### Observability Dependencies

- **prometheus-client** (0.19+): Metrics export for Prometheus
- **python-json-logger** (2.0+): Structured JSON logging
- **opentelemetry-api** (1.21+): Distributed tracing (optional)

### Utility Dependencies

- **tenacity** (8.2+): Retry logic with exponential backoff
- **python-dotenv** (1.0+): Environment variable management
- **pydantic-settings** (2.1+): Settings management

### Production Dependencies

- **gunicorn** (21.2+): WSGI HTTP server (alternative to Uvicorn)
- **docker** (latest): Containerization
- **docker-compose** (latest): Multi-container orchestration

### Version Pinning Strategy

- Pin major and minor versions for stability
- Use virtual environments (venv or poetry)
- Lock dependencies with `requirements.txt` or `poetry.lock`
- Regular security updates via Dependabot or Renovate

