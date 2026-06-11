# Database Configuration and Migrations

## Overview

This document describes the database configuration and migration setup for the Support Ticket Triage Agent. The system uses PostgreSQL with async SQLAlchemy and Alembic for schema management.

## Requirements Coverage

This setup satisfies the following requirements:

- **Requirement 6.1**: Ticket persistence with UUID primary keys
- **Requirement 6.2**: Triage result persistence with foreign key references
- **Requirement 6.3**: Atomic transaction support for ticket and triage result operations
- **Requirement 12.4**: Database connection pooling with pool_size=20, max_overflow=20

## Architecture

### Database Configuration (`config/database.py`)

The database module provides:

1. **Async Engine Factory** (`create_engine`)
   - Creates async SQLAlchemy engines with connection pooling
   - Configurable pool size, overflow, and timeout
   - Automatic pool class selection (QueuePool for prod, NullPool for test)
   - Pool pre-ping enabled for stale connection detection
   - Connection recycling after 1 hour

2. **Session Factory** (`create_session_factory`)
   - Creates async session factories bound to engines
   - `expire_on_commit=False` for detached object access
   - Autoflush and autocommit disabled for explicit control

3. **FastAPI Dependency** (`get_session`)
   - Provides async sessions with automatic transaction management
   - Commits on success, rolls back on exceptions
   - Ensures proper cleanup in finally block

4. **Utility Functions**
   - `init_db()`: Create all tables (dev/testing only)
   - `drop_db()`: Drop all tables (testing only)
   - `check_db_connection()`: Health check for database connectivity

### Connection Pooling Configuration

Per **Requirement 12.4**, the system uses:

```python
pool_size = 20          # Base connection pool size
max_overflow = 20       # Additional connections during bursts
pool_timeout = 30       # Timeout for acquiring connection (seconds)
pool_pre_ping = True    # Test connections before use
pool_recycle = 3600     # Recycle connections after 1 hour
```

**Total capacity**: 40 connections (20 base + 20 overflow)

**Rationale**:
- 20 base connections provide adequate concurrency for most workloads
- 20 overflow connections handle traffic bursts
- Pool pre-ping prevents stale connection errors
- Hourly recycling avoids long-lived connection issues

### ORM Models (`models/orm.py`)

The system defines three tables:

#### 1. `tickets` Table
Stores customer support tickets with the following fields:
- `id` (UUID, primary key): Unique identifier
- `ticket_id` (String(50), unique): Business identifier (e.g., "TCK-12345")
- `customer_name` (String(255)): Customer name
- `customer_tier` (String(50)): Subscription tier (free, pro, enterprise)
- `ticket_text` (Text): Full ticket content
- `channel` (String(50)): Submission channel (email, chat, phone, web)
- `created_at` (DateTime with timezone): Original ticket creation time
- `received_at` (DateTime with timezone): System receipt time (auto)

**Indexes**:
- `idx_tickets_ticket_id`: Fast lookup by business ID
- `idx_tickets_customer_tier`: Filter by tier for analytics

#### 2. `triage_results` Table
Stores AI-generated triage classifications:
- `id` (UUID, primary key): Unique identifier
- `ticket_id` (UUID, foreign key): Reference to tickets table
- `category` (String(50)): Classification (billing, technical, etc.)
- `priority` (String(10)): Priority level (P1-P4)
- `queue` (String(100)): Routing queue name
- `summary` (Text): One-sentence summary
- `confidence` (Numeric(4,3)): Confidence score (0.000-1.000)
- `escalate` (Boolean): Escalation flag
- `processed_at` (DateTime with timezone): Processing timestamp (auto)
- `model_version` (String(50)): LLM model used
- `reasoning` (Text): Classification reasoning

**Foreign Key**: CASCADE delete when ticket is deleted

**Indexes**:
- `idx_triage_ticket`: Fast lookup by ticket
- `idx_triage_queue`: Composite index for queue filtering (queue, priority, processed_at)
- `idx_triage_escalate`: Filter escalated tickets

#### 3. `triage_audit_log` Table
Audit trail for triage operations:
- `id` (UUID, primary key): Unique identifier
- `ticket_id` (UUID, foreign key): Reference to tickets table (nullable)
- `action` (String(100)): Action performed
- `old_values` (Text): Previous values (JSON)
- `new_values` (Text): New values (JSON)
- `performed_by` (String(255)): User/system identifier
- `performed_at` (DateTime with timezone): Action timestamp (auto)

**Foreign Key**: SET NULL when ticket is deleted (preserve audit trail)

**Indexes**:
- `idx_audit_ticket`: Fast lookup by ticket
- `idx_audit_performed_at`: Time-based queries

## Alembic Migrations

### Directory Structure

```
alembic/
├── env.py                      # Migration environment config
├── script.py.mako              # Migration template
└── versions/
    ├── .gitkeep
    └── 001_initial_schema.py   # Initial schema migration
```

### Configuration (`alembic.ini`)

Key settings:
- `script_location = alembic`: Migration scripts location
- `prepend_sys_path = .`: Add project root to Python path
- Logging configuration for migration output

### Environment Setup (`alembic/env.py`)

Features:
- **Async migrations**: Uses `async_engine_from_config` for async SQLAlchemy
- **Settings integration**: Loads DATABASE_URL from `config.settings`
- **Metadata import**: References `models.orm.Base.metadata` for autogenerate
- **Offline mode**: Supports SQL script generation
- **Online mode**: Direct database migrations with async support
- **Comparison options**: Enables type and default comparison

### Initial Migration (`alembic/versions/001_initial_schema.py`)

**Revision**: `001_initial_schema`

**Upgrade**: Creates all three tables with proper:
- Column definitions matching ORM models
- Foreign key constraints with cascade rules
- Indexes for performance optimization
- Server-side defaults for timestamps

**Downgrade**: Drops all tables and indexes in reverse order:
1. Drop audit_log table and indexes
2. Drop triage_results table and indexes
3. Drop tickets table and indexes

## Usage

### Initial Setup

1. **Install dependencies**:
   ```bash
   pip install -r requirements.txt
   ```

2. **Configure environment**:
   ```bash
   cp .env.example .env
   # Edit .env and set DATABASE_URL
   ```

3. **Run migrations**:
   ```bash
   alembic upgrade head
   ```

### Development Workflow

**Create a new migration**:
```bash
alembic revision -m "description"
```

**Autogenerate migration from model changes**:
```bash
alembic revision --autogenerate -m "description"
```

**Apply migrations**:
```bash
alembic upgrade head
```

**Rollback one migration**:
```bash
alembic downgrade -1
```

**Check current version**:
```bash
alembic current
```

**View migration history**:
```bash
alembic history
```

### FastAPI Integration

**Dependency injection**:
```python
from fastapi import Depends
from sqlalchemy.ext.asyncio import AsyncSession
from config.database import get_session

@app.post("/triage-ticket")
async def triage_ticket(
    request: TicketCreateRequest,
    session: AsyncSession = Depends(get_session)
):
    # Use session for database operations
    result = await session.execute(select(TicketORM))
    return result.scalars().all()
```

**Health checks**:
```python
from config.database import check_db_connection

@app.get("/health")
async def health_check():
    db_healthy = await check_db_connection()
    return {"status": "healthy" if db_healthy else "unhealthy"}
```

## Performance Considerations

### Connection Pool Sizing

The pool size of 20 is calculated for:
- **Expected concurrent requests**: ~50-100 req/s per instance
- **Average query time**: ~10-20ms
- **Safety margin**: 2x headroom for spikes

**Monitoring**:
- Track pool exhaustion via Prometheus metrics
- Alert when pool utilization exceeds 80%
- Scale horizontally if sustained high utilization

### Index Strategy

Indexes are optimized for:
- **ticket_id lookups**: Unique index for O(1) lookups
- **Queue queries**: Composite index (queue, priority, processed_at) for sorted results
- **Escalation filtering**: Boolean index for escalated tickets
- **Audit queries**: Time-based index for audit log searches

### Query Optimization

Best practices:
- Use `selectinload()` or `joinedload()` for eager loading
- Batch inserts with `session.bulk_insert_mappings()`
- Use `session.execute()` for raw SQL when needed
- Enable `echo=True` in dev to debug slow queries

## Testing

### Unit Tests

Located in `tests/test_database_config.py`:
- Engine creation with custom settings
- Session factory configuration
- Dependency injection behavior
- Connection health checks
- Pool configuration validation

**Run tests**:
```bash
pytest tests/test_database_config.py -v
```

### Integration Tests

For full integration tests:
1. Start test database container
2. Run migrations on test database
3. Execute repository tests
4. Tear down test database

```bash
# Using Docker
docker run -d --name test-postgres \
  -e POSTGRES_PASSWORD=testpass \
  -e POSTGRES_DB=triage_test_db \
  -p 5433:5432 postgres:15

# Run tests
TEST_DATABASE_URL=postgresql+asyncpg://postgres:testpass@localhost:5433/triage_test_db \
  pytest tests/

# Cleanup
docker stop test-postgres && docker rm test-postgres
```

## Troubleshooting

### Pool Exhausted

**Symptom**: `TimeoutError: QueuePool limit exceeded`

**Solutions**:
- Increase `pool_size` or `max_overflow`
- Check for connection leaks (missing `session.close()`)
- Reduce query execution time
- Scale horizontally

### Stale Connections

**Symptom**: `psycopg.OperationalError: server closed the connection`

**Solutions**:
- Enabled by default via `pool_pre_ping=True`
- Reduce `pool_recycle` time if issue persists
- Check firewall/load balancer timeout settings

### Migration Conflicts

**Symptom**: `Multiple heads detected`

**Solutions**:
```bash
alembic merge -m "merge branches"
alembic upgrade head
```

### Async/Await Errors

**Symptom**: `RuntimeError: This event loop is already running`

**Solutions**:
- Ensure all database calls use `await`
- Use `AsyncSession` not `Session`
- Don't mix sync and async drivers

## Security

### Connection String Security

**Never commit credentials**:
- Use environment variables for DATABASE_URL
- Use secrets management in production (AWS Secrets Manager, HashiCorp Vault)
- Rotate credentials regularly

### SQL Injection Prevention

**SQLAlchemy ORM prevents injection**:
- Always use parameterized queries
- Never concatenate user input into SQL strings
- Use ORM methods instead of raw SQL when possible

### Audit Logging

All data modifications should be audited:
- Use `AuditLogORM` for tracking changes
- Include user identity in audit logs
- Retain audit logs per compliance requirements (90 days default)

## Monitoring

### Prometheus Metrics

Expose these metrics:
- `db_connections_active`: Active connections
- `db_connections_idle`: Idle connections in pool
- `db_query_duration_seconds`: Query latency histogram
- `db_errors_total`: Database errors by type

### Health Checks

Implement health check endpoint:
```python
@app.get("/health/db")
async def db_health():
    return {
        "healthy": await check_db_connection(),
        "pool_size": engine.pool.size(),
        "pool_checked_in": engine.pool.checkedin(),
    }
```

## References

- [SQLAlchemy Async Documentation](https://docs.sqlalchemy.org/en/20/orm/extensions/asyncio.html)
- [Alembic Tutorial](https://alembic.sqlalchemy.org/en/latest/tutorial.html)
- [PostgreSQL Async Driver (asyncpg)](https://magicstack.github.io/asyncpg/)
- [FastAPI Database Dependencies](https://fastapi.tiangolo.com/tutorial/sql-databases/)
