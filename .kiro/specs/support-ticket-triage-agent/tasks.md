# Implementation Plan: Support Ticket Triage Agent

## Overview

This implementation plan breaks down the Support Ticket Triage Agent system into incremental, testable steps. Each task builds on previous work to create a production-ready AI-powered ticket classification and routing system using FastAPI, LangGraph, PostgreSQL, and Redis.

The implementation follows a layered architecture approach: Foundation → Infrastructure → Agent Layer → Services → API → Testing → Deployment.

## Tasks

- [ ] 1. Foundation and infrastructure setup
  - [x] 1.1 Set up project structure and dependencies
    - Create project directory structure (api/, models/, repositories/, services/, agents/, config/, tests/)
    - Create requirements.txt with core dependencies: FastAPI, Uvicorn, Pydantic, SQLAlchemy, asyncpg, redis, LangChain, LangGraph, OpenAI
    - Create pyproject.toml for project metadata and build configuration
    - Set up .env.example with environment variable templates
    - _Requirements: 12.3, 12.4, 12.5_

  - [x] 1.2 Configure database connection and migrations
    - Create config/database.py with async SQLAlchemy engine and session factory
    - Configure connection pooling (pool_size=20, max_overflow=20)
    - Create Alembic migrations directory and configuration
    - Write initial migration for tickets and triage_results tables with indexes
    - _Requirements: 6.1, 6.2, 6.3, 12.4_

  - [x] 1.3 Write property test for database connection pooling
    - **Property: Connection Pool Integrity**
    - **Validates: Requirements 12.4**
    - Test that concurrent database operations respect pool limits
    - Verify connection reuse across requests

  - [~] 1.4 Implement domain models with validation
    - Create models/domain.py with Ticket and TriageResult Pydantic models
    - Define Category, Priority, CustomerTier, Channel enums
    - Add field validators for ticket_id pattern (TCK-\\d+), text length constraints (min 10, max 5000)
    - Add confidence bounds validator (0.0 to 1.0)
    - _Requirements: 1.1, 1.2, 2.5, 2.6, 8.8, 8.9, 8.10, 8.11, 15.6_

  - [~] 1.5 Write property test for domain model validation
    - **Property 1: Classification Correctness**
    - **Property 2: Confidence Bounds**
    - **Property 11: Valid Priority Assignment**
    - **Property 14: Input Validation Enforcement**
    - **Validates: Requirements 1.1, 1.2, 2.5, 2.6, 8.8, 8.9, 8.10, 8.11**
    - Use Hypothesis to generate random tickets and verify validation rules
    - Test enum constraints and boundary conditions

  - [~] 1.6 Create ORM models for database persistence
    - Create models/orm.py with SQLAlchemy ORM classes (TicketORM, TriageResultORM)
    - Define table schemas with UUID primary keys and foreign key relationships
    - Add indexes: ticket_id (unique), (queue, priority, processed_at) composite, escalate flag
    - Configure cascade delete for GDPR compliance
    - _Requirements: 6.1, 6.2, 11.5_

  - [~] 1.7 Set up Redis cache client
    - Create config/redis.py with async Redis connection factory
    - Configure connection pooling (pool_size=50)
    - Implement graceful fallback when Redis unavailable
    - _Requirements: 7.1, 7.2, 9.9, 12.5_

- [ ] 2. Repository layer implementation
  - [~] 2.1 Implement abstract repository interface
    - Create repositories/base.py with TicketRepository abstract base class
    - Define methods: save_ticket, get_ticket, save_triage_result, get_triage_result, get_tickets_by_queue
    - Add docstrings with preconditions and postconditions
    - _Requirements: 6.1, 6.2, 6.3_

  - [~] 2.2 Implement PostgreSQL repository
    - Create repositories/postgres_repository.py implementing TicketRepository
    - Implement save_ticket with idempotent behavior (handle duplicate ticket_id)
    - Implement save_triage_result with transaction management
    - Implement get_ticket and get_triage_result with ORM queries
    - Implement get_tickets_by_queue with pagination support
    - _Requirements: 6.1, 6.2, 6.5, 6.6_

  - [~] 2.3 Write unit tests for repository layer
    - Mock AsyncSession for isolated testing
    - Test CRUD operations with valid and invalid inputs
    - Test transaction rollback on errors
    - Test duplicate ticket_id handling (idempotency)
    - _Requirements: 6.3, 6.4, 6.5_

  - [~] 2.4 Write property test for transaction atomicity
    - **Property 8: Transaction Atomicity**
    - **Validates: Requirements 6.3, 6.4**
    - Test that save operations are all-or-nothing
    - Simulate transaction failures and verify rollback

  - [~] 2.5 Implement cache repository wrapper
    - Create repositories/cached_repository.py decorating PostgreSQL repository
    - Implement cache-aside pattern (check cache, miss → query DB, populate cache)
    - Set TTL to 3600 seconds (1 hour)
    - Handle Redis failures gracefully (continue with DB-only operations)
    - _Requirements: 7.1, 7.2, 7.3, 7.4, 7.5, 7.6, 9.9, 9.10_

  - [~] 2.6 Write property test for caching behavior
    - **Property 7: Idempotency**
    - **Property 15: Cache Persistence**
    - **Validates: Requirements 6.5, 7.1, 7.3, 7.4, 7.5**
    - Test cache hit/miss scenarios
    - Test TTL expiration behavior
    - Test idempotency of repeated triage calls

- [ ] 3. LLM integration layer
  - [~] 3.1 Create LLM client configuration
    - Create config/llm_config.py with LLMConfig dataclass
    - Configure model (gpt-4o-mini), temperature (0.3), max_tokens (500), timeout (10s)
    - Load OpenAI API key from environment
    - _Requirements: 1.4, 4.4, 11.4, 12.1_

  - [~] 3.2 Implement LLM client with classification
    - Create services/llm_client.py with LLMClient class
    - Implement classify() method with LangChain ChatOpenAI integration
    - Design classification prompt template with category options and confidence scoring
    - Parse JSON output with structured output mode
    - _Requirements: 1.1, 1.2, 1.3, 15.3_

  - [~] 3.3 Write unit tests for LLM client classification
    - Mock OpenAI API responses with pytest-httpx
    - Test classification with various ticket types
    - Test JSON parsing and validation
    - _Requirements: 1.1, 1.2, 1.3_

  - [~] 3.4 Implement LLM prioritization
    - Add prioritize() method to LLMClient
    - Design prioritization prompt including customer tier and urgency indicators
    - Parse priority (P1-P4), escalation flag, and confidence score
    - _Requirements: 2.1, 2.2, 2.3, 2.4, 2.5, 2.6_

  - [~] 3.5 Write unit tests for LLM prioritization
    - Test enterprise billing/technical tier priority elevation
    - Test urgency keyword detection (urgent, critical, down, broken)
    - Test free tier deprioritization
    - _Requirements: 2.1, 2.2, 2.3, 2.4_

  - [~] 3.6 Implement LLM summarization
    - Add summarize() method to LLMClient
    - Design summarization prompt (1 sentence, max 20 words)
    - Add length validation (10-200 characters)
    - _Requirements: 4.1, 4.2, 4.3, 4.4_

  - [~] 3.7 Write property test for summarization constraints
    - **Property 9: Summary Length Constraint**
    - **Validates: Requirements 4.1, 4.2**
    - Use Hypothesis to test with various ticket texts
    - Verify summary always meets length requirements

  - [~] 3.8 Implement retry logic with exponential backoff
    - Add retry_with_backoff() utility function using tenacity library
    - Configure max_retries=3, delays=[1s, 2s, 4s]
    - Handle LLMTimeoutError and LLMRateLimitError
    - _Requirements: 9.1, 9.2, 9.4_

  - [~] 3.9 Write unit tests for retry mechanism
    - Test successful retry after transient failure
    - Test exhausted retries leading to fallback
    - Test exponential backoff timing
    - _Requirements: 9.1, 9.2_

  - [~] 3.10 Implement circuit breaker pattern
    - Create services/circuit_breaker.py with CircuitBreaker class
    - Configure failure_threshold=5, timeout=60s for half-open state
    - Track state transitions (closed → open → half-open → closed)
    - _Requirements: 9.5, 9.6, 9.7_

  - [~] 3.11 Write unit tests for circuit breaker
    - Test circuit opening after threshold failures
    - Test half-open state transition after timeout
    - Test circuit closing after successful half-open test
    - _Requirements: 9.5, 9.6, 9.7_

- [ ] 4. Checkpoint - Verify LLM integration
  - Ensure all tests pass, ask the user if questions arise.

- [ ] 5. Agent layer with LangGraph
  - [~] 5.1 Define LangGraph state schema
    - Create agents/triage_state.py with TriageState TypedDict
    - Define state fields: ticket, category, priority, queue, summary, confidence, reasoning, escalate
    - _Requirements: 14.1, 14.3, 14.4, 14.5, 14.6_

  - [~] 5.2 Implement classification node
    - Create agents/triage_agent.py with TriageAgent class
    - Implement classify_node() method calling LLMClient.classify()
    - Update state with category, confidence, reasoning
    - _Requirements: 1.1, 1.2, 1.3, 14.3_

  - [~] 5.3 Implement prioritization node
    - Implement prioritize_node() method calling LLMClient.prioritize()
    - Update state with priority, escalation flag
    - Calculate weighted average confidence
    - _Requirements: 2.1, 2.2, 2.3, 2.4, 2.5, 2.6, 14.4_

  - [~] 5.4 Implement queue routing node
    - Implement route_node() method with deterministic routing logic
    - Apply category-to-queue mapping (billing→billing_support, technical→tech_support, etc.)
    - Handle P1 priority routing to priority_queue
    - Handle P2 priority suffix (_priority)
    - _Requirements: 3.1, 3.2, 3.3, 3.4, 3.5, 3.6, 3.7, 3.8, 3.9_

  - [~] 5.5 Write property test for queue routing
    - **Property 5: Queue Routing Determinism**
    - **Property 6: Category-Based Queue Mapping**
    - **Validates: Requirements 3.1-3.9**
    - Test all category-priority combinations
    - Verify deterministic output for same inputs

  - [~] 5.6 Implement summarization node
    - Implement summarize_node() method calling LLMClient.summarize()
    - Update state with summary text
    - _Requirements: 4.1, 4.2, 4.3, 14.6_

  - [~] 5.7 Build LangGraph state machine
    - Implement _build_graph() method constructing StateGraph
    - Add nodes: classify, prioritize, route, summarize
    - Define edges: classify → prioritize → route → summarize → END
    - Set entry point to classify node
    - _Requirements: 14.1, 14.2_

  - [~] 5.8 Write property test for state transitions
    - **Property 16: LangGraph State Transitions**
    - **Validates: Requirements 14.2, 14.3, 14.4, 14.5, 14.6**
    - Test workflow executes nodes in correct sequence
    - Verify each node populates expected state fields

  - [~] 5.9 Implement agent execute method
    - Implement execute() method running compiled graph
    - Handle LLM errors with try-catch and fallback to escalation
    - Return final TriageState with all fields populated
    - _Requirements: 14.2, 14.7_

  - [~] 5.10 Write integration tests for agent workflow
    - Mock LLM client responses
    - Test complete workflow execution
    - Test error handling and fallback behavior
    - _Requirements: 14.1, 14.2_

- [ ] 6. Application services layer
  - [~] 6.1 Implement confidence handler
    - Create services/confidence_handler.py with ConfidenceHandler class
    - Implement evaluate() method calculating confidence levels (high ≥0.9, medium ≥0.7, low <0.7)
    - Implement should_escalate() method with threshold and category rules
    - Handle enterprise billing auto-escalation
    - _Requirements: 5.1, 5.2, 5.3, 5.4, 5.5, 5.6, 5.7_

  - [~] 6.2 Write property test for confidence evaluation
    - **Property 4: Escalation Consistency**
    - **Property 10: Escalation-Action Consistency**
    - **Property 12: Confidence Level Thresholds**
    - **Property 13: Enterprise Billing Escalation**
    - **Validates: Requirements 5.1-5.7**
    - Test threshold boundaries
    - Test enterprise billing escalation rule

  - [~] 6.3 Implement event publisher
    - Create services/event_publisher.py with EventPublisher class
    - Define TicketTriagedEvent domain event
    - Implement publish() method (stub for future message queue integration)
    - _Requirements: 13.7_

  - [~] 6.4 Implement triage service orchestration
    - Create services/triage_service.py with TriageService class
    - Inject dependencies: TriageAgent, TicketRepository, ConfidenceHandler, EventPublisher, CacheClient
    - Implement triage_ticket() method orchestrating complete workflow
    - Validate input, check cache, save ticket, execute agent, evaluate confidence, save result, cache, publish event
    - _Requirements: 6.1, 6.2, 6.3, 7.3, 7.4, 7.5, 12.1_

  - [~] 6.5 Write integration tests for triage service
    - Test complete triage workflow with mocked dependencies
    - Test cache hit scenario (skip agent execution)
    - Test duplicate ticket handling (idempotency)
    - Test error scenarios (DB failure, LLM failure, Redis failure)
    - _Requirements: 6.3, 6.4, 6.5, 7.3, 7.4, 9.8, 9.9_

  - [~] 6.6 Implement get_ticket_with_triage method
    - Add get_ticket_with_triage() to TriageService
    - Query ticket and triage result from repository
    - Handle missing ticket scenarios (return 404)
    - _Requirements: 8.5_

- [ ] 7. Checkpoint - Verify service layer
  - Ensure all tests pass, ask the user if questions arise.

- [ ] 8. API layer with FastAPI
  - [~] 8.1 Create FastAPI application setup
    - Create api/main.py with FastAPI app instance
    - Configure middleware: CORS, authentication, logging, error handling
    - Set up OpenAPI documentation
    - _Requirements: 8.1, 15.5_

  - [~] 8.2 Implement dependency injection
    - Create api/dependencies.py with DI factories
    - Implement get_database_session(), get_triage_service(), get_repository()
    - Configure dependency lifecycle (per-request, singleton)
    - _Requirements: 12.3_

  - [~] 8.3 Define API request/response schemas
    - Create api/schemas.py with Pydantic models
    - Define TicketCreateRequest, TriageResponse, TicketStatusResponse, HealthResponse
    - Add validation matching domain model constraints
    - _Requirements: 8.2, 8.3, 8.9, 8.10, 8.11_

  - [~] 8.4 Implement POST /triage-ticket endpoint
    - Create api/endpoints/triage.py with triage_ticket endpoint
    - Validate request body with TicketCreateRequest
    - Call TriageService.triage_ticket()
    - Return TriageResponse with HTTP 200
    - Handle validation errors (422), processing errors (500)
    - _Requirements: 8.1, 8.2, 8.3, 8.4_

  - [~] 8.5 Write unit tests for triage endpoint
    - Mock TriageService
    - Test valid request returns 200 with triage result
    - Test validation errors return 422 with field details
    - Test processing errors return 500
    - _Requirements: 8.2, 8.3, 8.4_

  - [~] 8.6 Implement GET /ticket-status/{ticket_id} endpoint
    - Add get_ticket_status endpoint
    - Validate ticket_id path parameter
    - Call TriageService.get_ticket_with_triage()
    - Return TicketStatusResponse with HTTP 200
    - Handle missing ticket (404)
    - _Requirements: 8.5_

  - [~] 8.7 Write unit tests for status endpoint
    - Test valid ticket_id returns 200 with status
    - Test invalid ticket_id returns 404
    - _Requirements: 8.5_

  - [~] 8.8 Implement GET /health endpoint
    - Create api/endpoints/health.py with health_check endpoint
    - Check database connectivity (query SELECT 1)
    - Check Redis connectivity (ping command)
    - Return status: healthy (all OK), degraded (Redis down), unhealthy (DB down)
    - _Requirements: 8.6, 8.7, 9.10_

  - [~] 8.9 Write unit tests for health endpoint
    - Test healthy status when all dependencies operational
    - Test degraded status when Redis unavailable
    - Test unhealthy status when database unavailable
    - _Requirements: 8.7, 9.10_

  - [~] 8.10 Implement authentication middleware
    - Create api/middleware/auth.py with bearer token validation
    - Validate JWT tokens from Authorization header
    - Return 401 for invalid/missing tokens
    - _Requirements: 10.1, 10.2_

  - [~] 8.11 Implement rate limiting middleware
    - Create api/middleware/rate_limit.py using Redis for counter storage
    - Implement per-user rate limit (100 req/min)
    - Implement global rate limit (5000 req/min)
    - Return 429 when limits exceeded
    - _Requirements: 10.5, 10.6_

  - [~] 8.12 Write integration tests for API endpoints
    - Use TestClient from FastAPI
    - Test end-to-end request/response flows
    - Test authentication and rate limiting
    - _Requirements: 8.1, 8.2, 8.4, 8.5, 10.1, 10.2, 10.5_

- [ ] 9. Security and data privacy
  - [~] 9.1 Implement input sanitization
    - Create utils/sanitization.py with sanitize_text() function
    - Remove PII patterns (email addresses, phone numbers) from ticket text before LLM calls
    - Implement prompt injection prevention (limit length, escape special characters)
    - _Requirements: 11.3, 11.8, 15.2, 15.4_

  - [~] 9.2 Write unit tests for sanitization
    - Test email and phone number removal
    - Test prompt injection prevention
    - _Requirements: 11.8, 15.2_

  - [~] 9.3 Configure data encryption
    - Enable pgcrypto extension in PostgreSQL
    - Encrypt sensitive fields in database (customer_name, ticket_text)
    - Configure TLS 1.3 for API endpoints
    - _Requirements: 11.1, 11.2_

  - [~] 9.4 Implement audit logging
    - Create models/audit_log.py with AuditLog ORM model
    - Log all data access with user identity, timestamp, operation type
    - _Requirements: 11.7_

  - [~] 9.5 Implement data retention policy
    - Create maintenance/data_retention.py with purge_old_tickets() function
    - Schedule automatic deletion of tickets older than 90 days
    - Implement cascade delete for GDPR compliance
    - _Requirements: 11.5, 11.6_

- [ ] 10. Observability and monitoring
  - [~] 10.1 Set up structured logging
    - Create config/logging.py with JSON log formatter
    - Configure log levels, handlers, and formatters
    - Implement PII redaction in logs
    - _Requirements: 11.3, 13.7, 13.8_

  - [~] 10.2 Implement Prometheus metrics
    - Create api/middleware/metrics.py with Prometheus instrumentation
    - Export metrics: request_latency (P50, P95, P99), throughput, error_rate, cache_hit_rate
    - Add custom metrics for LLM latency breakdown
    - _Requirements: 13.1, 13.2, 13.3, 13.4, 13.5, 13.6_

  - [~] 10.3 Configure alerting thresholds
    - Define alerting rules in prometheus_alerts.yml
    - Configure alerts: P95 latency >3s (warning), error rate >5% (critical), cache hit rate <30% (warning)
    - _Requirements: 13.9, 13.10, 13.11, 13.12_

- [ ] 11. Testing and quality assurance
  - [~] 11.1 Write property-based tests for core properties
    - **Property 3: Priority Ordering**
    - **Validates: Requirements 2.1, 2.2**
    - Use Hypothesis to generate enterprise tier tickets with billing/technical categories
    - Verify priority is always P1 or P2

  - [~] 11.2 Write integration tests for complete workflows
    - Test end-to-end triage with real database (PostgreSQL testcontainer)
    - Test cache invalidation and TTL behavior
    - Test concurrent request handling
    - _Requirements: 6.3, 6.4, 7.3, 7.6, 12.1, 12.2_

  - [~] 11.3 Write load tests for performance validation
    - Use Locust or k6 for load testing
    - Test throughput target (1000 req/s per instance)
    - Test latency target (P95 <2s)
    - _Requirements: 12.1, 12.2_

  - [~] 11.4 Write security tests
    - Test SQL injection prevention
    - Test prompt injection prevention
    - Test authentication bypass attempts
    - Test rate limiting enforcement
    - _Requirements: 15.1, 15.2, 10.1, 10.5_

- [ ] 12. Deployment and infrastructure
  - [~] 12.1 Create Dockerfile
    - Write Dockerfile with multi-stage build
    - Use Python 3.11 slim base image
    - Install production dependencies only
    - Configure uvicorn for production (workers, host, port)
    - _Requirements: 12.3_

  - [~] 12.2 Create Docker Compose configuration
    - Write docker-compose.yml with services: api, postgres, redis
    - Configure environment variables and volumes
    - Set up networking between services
    - _Requirements: 12.3, 12.4, 12.5_

  - [~] 12.3 Configure environment variables
    - Create .env.example with all required variables
    - Document: DATABASE_URL, REDIS_URL, OPENAI_API_KEY, LOG_LEVEL, JWT_SECRET
    - _Requirements: 10.1, 11.4_

  - [~] 12.4 Set up database migrations
    - Create Alembic migration scripts for schema changes
    - Add migration for indexes and constraints
    - Document migration process
    - _Requirements: 6.1, 6.2_

  - [~] 12.5 Create deployment documentation
    - Write DEPLOYMENT.md with instructions for Docker deployment
    - Document environment setup, database initialization, secrets management
    - Include troubleshooting guide
    - _Requirements: 12.3_

- [ ] 13. Final checkpoint and integration
  - [~] 13.1 Run full test suite
    - Execute all unit tests, integration tests, property tests
    - Verify test coverage meets targets (90%+ line coverage)
    - _Requirements: All_

  - [~] 13.2 Perform end-to-end smoke testing
    - Deploy locally with Docker Compose
    - Submit test tickets through API
    - Verify triage results in database
    - Check logs and metrics
    - _Requirements: 8.1, 8.4, 8.5, 13.1-13.8_

  - [~] 13.3 Validate performance requirements
    - Run load tests and verify throughput (1000 req/s) and latency (P95 <2s) targets
    - Monitor resource usage (CPU, memory, connections)
    - _Requirements: 12.1, 12.2, 12.3_

  - [~] 13.4 Review security and compliance
    - Verify PII redaction in logs
    - Verify encryption at rest and in transit
    - Verify authentication and authorization
    - _Requirements: 10.1-10.4, 11.1-11.9_

  - [ ] 13.5 Final checkpoint - Ensure all tests pass
    - Ensure all tests pass, ask the user if questions arise.

## Notes

- Tasks marked with `*` are optional and can be skipped for faster MVP
- Each task references specific requirements for traceability
- Property tests validate universal correctness properties from the design
- Checkpoints ensure incremental validation and allow for user feedback
- The implementation uses Python with FastAPI, LangGraph, SQLAlchemy, and Redis
- All LLM calls use OpenAI GPT-4o-mini with structured output parsing
- The system follows Domain-Driven Design with clear layer separation
