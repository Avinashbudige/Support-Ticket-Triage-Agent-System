# Quick Start: Database Setup

This guide gets you up and running with the database in 5 minutes.

## Prerequisites

- Python 3.10+
- PostgreSQL 13+ running locally or remotely
- Dependencies installed: `pip install -r requirements.txt`

## Step 1: Configure Database URL

Copy the environment template and set your database URL:

```bash
cp .env.example .env
```

Edit `.env` and update the database URL:

```bash
DATABASE_URL=postgresql+asyncpg://username:password@localhost:5432/triage_db
```

**Example URLs**:
- Local: `postgresql+asyncpg://postgres:password@localhost:5432/triage_db`
- Docker: `postgresql+asyncpg://postgres:password@postgres:5432/triage_db`
- Cloud: `postgresql+asyncpg://user:pass@db.example.com:5432/triage_db`

> **Note**: The `+asyncpg` is required for async support.

## Step 2: Create Database

If the database doesn't exist, create it:

```bash
# Using psql
createdb triage_db

# Or via SQL
psql -U postgres -c "CREATE DATABASE triage_db;"
```

## Step 3: Run Migrations

Apply the schema migrations:

```bash
alembic upgrade head
```

Expected output:
```
INFO  [alembic.runtime.migration] Context impl PostgresqlImpl.
INFO  [alembic.runtime.migration] Will assume transactional DDL.
INFO  [alembic.runtime.migration] Running upgrade  -> 001_initial_schema, Initial schema for tickets and triage results
```

## Step 4: Verify Setup

Check that migrations were applied:

```bash
alembic current
```

Expected output:
```
001_initial_schema (head)
```

Or use the helper script:

```bash
python scripts/init_database.py --check --info
```

## Quick Verification

Test the database connection in Python:

```python
import asyncio
from config.database import check_db_connection

async def test():
    connected = await check_db_connection()
    print(f"Database connected: {connected}")

asyncio.run(test())
```

## Common Issues

### "Module not found: asyncpg"

**Solution**: Install dependencies
```bash
pip install -r requirements.txt
```

### "Connection refused"

**Solution**: Verify PostgreSQL is running
```bash
pg_isready -h localhost -p 5432
```

### "Database does not exist"

**Solution**: Create the database
```bash
createdb triage_db
```

### "Password authentication failed"

**Solution**: Check credentials in `.env`
```bash
# Verify with psql
psql postgresql://username:password@localhost:5432/triage_db
```

## What's Created

The migrations create three tables:

1. **tickets**: Customer support tickets
2. **triage_results**: AI classification results
3. **triage_audit_log**: Audit trail

With 8 performance indexes for fast queries.

## Next Steps

- Read [DATABASE_SETUP.md](./DATABASE_SETUP.md) for detailed documentation
- Read [alembic/README.md](../alembic/README.md) for migration guide
- Implement repository layer (Task 2.2)
- Build API endpoints (Task 4.x)

## Development Commands

```bash
# Check current migration version
alembic current

# View migration history
alembic history

# Create new migration
alembic revision -m "description"

# Rollback one migration
alembic downgrade -1

# Reset database (destructive!)
python scripts/init_database.py --reset
```

## Connection Pooling

Default configuration (from Requirement 12.4):
- Pool size: 20 connections
- Max overflow: 20 connections
- Total capacity: 40 connections
- Pool timeout: 30 seconds

These are configured in `.env` and can be adjusted if needed.

## Support

For issues or questions:
1. Check [DATABASE_SETUP.md](./DATABASE_SETUP.md) for detailed docs
2. Check [alembic/README.md](../alembic/README.md) for migration help
3. Review error messages in logs
4. Verify PostgreSQL logs for connection issues

---

**You're ready!** The database is configured and migrations are applied. You can now implement the repository layer and API endpoints.
