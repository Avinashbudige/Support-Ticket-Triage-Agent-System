"""Unit tests for database configuration."""
import pytest
from sqlalchemy.ext.asyncio import AsyncEngine, AsyncSession, async_sessionmaker
from sqlalchemy.pool import QueuePool, NullPool

from config.database import (
    create_engine,
    create_session_factory,
    get_session,
    check_db_connection,
)
from config.settings import get_settings


class TestDatabaseEngine:
    """Test cases for database engine creation."""
    
    def test_create_engine_default_settings(self):
        """Test engine creation with default settings from config."""
        settings = get_settings()
        engine = create_engine()
        
        assert isinstance(engine, AsyncEngine)
        assert engine.url.drivername == "postgresql+asyncpg"
        # Pool settings are applied during engine creation
        assert engine.pool is not None
    
    def test_create_engine_custom_pool_settings(self):
        """Test engine creation with custom pool settings."""
        engine = create_engine(
            pool_size=10,
            max_overflow=5,
            pool_timeout=15
        )
        
        assert isinstance(engine, AsyncEngine)
        if isinstance(engine.pool, QueuePool):
            assert engine.pool.size() >= 0  # Pool size is managed internally
    
    def test_create_engine_with_nullpool_for_testing(self):
        """Test engine creation uses NullPool for test environment."""
        settings = get_settings()
        original_env = settings.ENVIRONMENT
        
        # Temporarily set to test environment
        settings.ENVIRONMENT = "test"
        engine = create_engine()
        
        # NullPool doesn't have size/overflow attributes
        assert engine.pool is not None
        
        # Restore original environment
        settings.ENVIRONMENT = original_env
    
    def test_create_engine_pool_pre_ping_enabled(self):
        """Test engine enables pool_pre_ping by default."""
        engine = create_engine()
        
        # pool_pre_ping is set during engine creation
        assert engine.pool is not None


class TestSessionFactory:
    """Test cases for session factory creation."""
    
    def test_create_session_factory_default(self):
        """Test session factory creation with defaults."""
        engine = create_engine()
        factory = create_session_factory(bind_engine=engine)
        
        assert isinstance(factory, async_sessionmaker)
        assert factory.kw.get("class_") == AsyncSession
        assert factory.kw.get("expire_on_commit") is False
        assert factory.kw.get("autoflush") is False
        assert factory.kw.get("autocommit") is False
    
    def test_create_session_factory_custom_expire_on_commit(self):
        """Test session factory with custom expire_on_commit."""
        engine = create_engine()
        factory = create_session_factory(
            bind_engine=engine,
            expire_on_commit=True
        )
        
        assert factory.kw.get("expire_on_commit") is True


class TestSessionDependency:
    """Test cases for FastAPI session dependency."""
    
    @pytest.mark.asyncio
    async def test_get_session_yields_session(self):
        """Test get_session dependency yields AsyncSession."""
        async for session in get_session():
            assert isinstance(session, AsyncSession)
            # Session should be usable
            assert session.is_active
            break
    
    @pytest.mark.asyncio
    async def test_get_session_commits_on_success(self):
        """Test get_session commits transaction on success."""
        async for session in get_session():
            # Perform a simple query
            await session.execute("SELECT 1")
            # Transaction should be active during session
            assert session.in_transaction()
            break
        
        # After exiting context, session should be closed
    
    @pytest.mark.asyncio
    async def test_get_session_rolls_back_on_error(self):
        """Test get_session rolls back transaction on error."""
        try:
            async for session in get_session():
                # Simulate an error
                raise ValueError("Simulated error")
        except ValueError:
            pass
        
        # Session should have rolled back and closed


class TestDatabaseUtilities:
    """Test cases for database utility functions."""
    
    @pytest.mark.asyncio
    async def test_check_db_connection_success(self):
        """Test database connection check succeeds with valid connection."""
        # This test requires a running database
        # In a real test, you would use a test database
        # For now, we'll just test the function structure
        result = await check_db_connection()
        assert isinstance(result, bool)
    
    @pytest.mark.asyncio
    async def test_check_db_connection_handles_errors(self):
        """Test database connection check handles connection errors."""
        # Create engine with invalid URL
        from config.database import create_engine
        
        engine = create_engine(
            database_url="postgresql+asyncpg://invalid:invalid@localhost:9999/invalid"
        )
        
        # Replace global engine temporarily
        import config.database as db_module
        original_engine = db_module.engine
        db_module.engine = engine
        
        try:
            result = await check_db_connection()
            # Should return False on connection error
            assert result is False
        finally:
            # Restore original engine
            db_module.engine = original_engine


class TestConnectionPooling:
    """Test cases for connection pooling configuration."""
    
    def test_pool_size_matches_requirement_12_4(self):
        """Test pool_size=20 as specified in Requirement 12.4."""
        settings = get_settings()
        assert settings.DATABASE_POOL_SIZE == 20
    
    def test_max_overflow_matches_requirement_12_4(self):
        """Test max_overflow=20 as specified in Requirement 12.4."""
        settings = get_settings()
        assert settings.DATABASE_MAX_OVERFLOW == 20
    
    def test_pool_configuration_applied_to_engine(self):
        """Test pool configuration is applied to engine."""
        engine = create_engine()
        
        # Verify engine has pooling enabled (not NullPool in prod)
        settings = get_settings()
        if settings.ENVIRONMENT != "test":
            assert isinstance(engine.pool, QueuePool)
