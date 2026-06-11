"""Database configuration with async SQLAlchemy engine and session management."""
from typing import AsyncGenerator
from sqlalchemy.ext.asyncio import (
    create_async_engine,
    AsyncSession,
    AsyncEngine,
    async_sessionmaker
)
from sqlalchemy.pool import NullPool
from config.settings import get_settings

settings = get_settings()


def create_engine(
    database_url: str | None = None,
    echo: bool | None = None,
    pool_size: int | None = None,
    max_overflow: int | None = None,
    pool_timeout: int | None = None,
    pool_pre_ping: bool = True,
    **kwargs
) -> AsyncEngine:
    """
    Create async SQLAlchemy engine with connection pooling.
    
    Args:
        database_url: Database connection string (defaults to settings.DATABASE_URL)
        echo: Echo SQL statements to logs (defaults to settings.DATABASE_ECHO)
        pool_size: Connection pool size (defaults to settings.DATABASE_POOL_SIZE)
        max_overflow: Max overflow connections (defaults to settings.DATABASE_MAX_OVERFLOW)
        pool_timeout: Pool timeout in seconds (defaults to settings.DATABASE_POOL_TIMEOUT)
        pool_pre_ping: Test connections before using (default True)
        **kwargs: Additional engine arguments
        
    Returns:
        Configured AsyncEngine instance
        
    Note:
        - pool_size=20 provides adequate concurrency for most workloads
        - max_overflow=20 allows bursts up to 40 total connections
        - pool_pre_ping=True ensures stale connections are recycled
    """
    url = database_url or settings.DATABASE_URL
    echo_sql = echo if echo is not None else settings.DATABASE_ECHO
    size = pool_size or settings.DATABASE_POOL_SIZE
    overflow = max_overflow or settings.DATABASE_MAX_OVERFLOW
    timeout = pool_timeout or settings.DATABASE_POOL_TIMEOUT
    
    # Determine pool configuration based on environment
    # Use NullPool for testing to avoid connection leaks
    engine_kwargs = {
        "echo": echo_sql,
        "pool_pre_ping": pool_pre_ping,
        "pool_recycle": 3600,  # Recycle connections after 1 hour
        **kwargs
    }
    
    # Configure pooling based on environment
    if settings.ENVIRONMENT == "test":
        # NullPool for testing - no connection pooling
        engine_kwargs["poolclass"] = NullPool
    else:
        # For async engines, don't specify poolclass (use default AsyncAdaptedQueuePool)
        # Just configure pool parameters
        engine_kwargs.update({
            "pool_size": size,
            "max_overflow": overflow,
            "pool_timeout": timeout,
        })
    
    return create_async_engine(url, **engine_kwargs)


# Global engine instance
engine: AsyncEngine = create_engine()


def create_session_factory(
    bind_engine: AsyncEngine | None = None,
    expire_on_commit: bool = False,
    **kwargs
) -> async_sessionmaker[AsyncSession]:
    """
    Create async session factory.
    
    Args:
        bind_engine: Engine to bind sessions to (defaults to global engine)
        expire_on_commit: Whether to expire objects after commit (default False)
        **kwargs: Additional sessionmaker arguments
        
    Returns:
        Configured async_sessionmaker
        
    Note:
        - expire_on_commit=False allows accessing attributes after commit
        - This is useful for detached object access in API responses
    """
    bind = bind_engine or engine
    
    return async_sessionmaker(
        bind=bind,
        class_=AsyncSession,
        expire_on_commit=expire_on_commit,
        autoflush=False,
        autocommit=False,
        **kwargs
    )


# Global session factory
AsyncSessionLocal: async_sessionmaker[AsyncSession] = create_session_factory()


async def get_session() -> AsyncGenerator[AsyncSession, None]:
    """
    FastAPI dependency for database sessions.
    
    Provides transactional session management with automatic:
    - Commit on successful completion
    - Rollback on exceptions
    - Session cleanup in finally block
    
    Yields:
        AsyncSession instance
        
    Example:
        @app.get("/tickets")
        async def get_tickets(session: AsyncSession = Depends(get_session)):
            result = await session.execute(select(TicketORM))
            return result.scalars().all()
    """
    session = AsyncSessionLocal()
    try:
        yield session
        await session.commit()
    except Exception:
        await session.rollback()
        raise
    finally:
        await session.close()


async def init_db() -> None:
    """
    Initialize database by creating all tables.
    
    Note:
        This is primarily for development/testing.
        In production, use Alembic migrations instead.
    """
    from models.orm import Base
    
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)


async def drop_db() -> None:
    """
    Drop all database tables.
    
    Warning:
        This is destructive and should only be used in testing.
    """
    from models.orm import Base
    
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.drop_all)


async def check_db_connection() -> bool:
    """
    Check if database connection is healthy.
    
    Returns:
        True if connection successful, False otherwise
        
    Used by:
        - Health check endpoint
        - Application startup validation
    """
    try:
        async with engine.connect() as conn:
            await conn.execute("SELECT 1")
        return True
    except Exception:
        return False
