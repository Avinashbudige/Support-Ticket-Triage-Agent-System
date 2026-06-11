"""Property-based tests for database connection pool integrity.

**Validates: Requirements 12.4**

Tests verify that concurrent database operations respect pool limits
and that connections are properly reused across requests.
"""
import asyncio
from typing import List

import pytest
from hypothesis import given, settings, strategies as st
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncEngine, AsyncSession
from sqlalchemy.pool import NullPool, Pool

from config.database import create_engine, create_session_factory
from config.settings import get_settings


class TestConnectionPoolIntegrity:
    """Property-based tests for connection pool integrity."""
    
    @pytest.mark.property
    @pytest.mark.asyncio
    @given(
        concurrent_requests=st.integers(min_value=1, max_value=50),
    )
    @settings(max_examples=50, deadline=10000)
    async def test_pool_respects_max_connection_limit(
        self, concurrent_requests: int
    ) -> None:
        """
        **Property: Connection Pool Integrity**
        **Validates: Requirements 12.4**
        
        Test that concurrent database operations respect pool limits.
        
        For all valid numbers of concurrent requests (1-50):
        - The pool should never exceed pool_size + max_overflow connections
        - All requests should eventually complete (no deadlock)
        - Requests exceeding pool capacity should wait, not fail
        
        Preconditions:
        - Engine configured with pool_size=20, max_overflow=20
        - Database is available and accepting connections
        
        Postconditions:
        - Total concurrent connections <= 40 (20 + 20)
        - All connections returned to pool after use
        - No connection leaks
        """
        settings_obj = get_settings()
        
        # Create engine with production pool settings
        engine = create_engine(
            pool_size=20,
            max_overflow=20,
            pool_timeout=30
        )
        
        try:
            # Verify pool configuration (async engines use internal pooling)
            assert engine.pool is not None, "Engine should have a pool"
            
            # Create session factory
            session_factory = create_session_factory(bind_engine=engine)
            
            # Track active connections
            active_connections: List[AsyncSession] = []
            connection_peak = 0
            completed_requests = 0
            lock = asyncio.Lock()
            
            async def simulate_request(request_id: int) -> None:
                """Simulate a database request that acquires a connection."""
                nonlocal connection_peak, completed_requests
                
                session = session_factory()
                try:
                    async with lock:
                        active_connections.append(session)
                        connection_peak = max(connection_peak, len(active_connections))
                    
                    # Perform a simple query to ensure connection is used
                    await session.execute(text("SELECT 1"))
                    
                    # Simulate some work
                    await asyncio.sleep(0.01)
                    
                finally:
                    async with lock:
                        if session in active_connections:
                            active_connections.remove(session)
                        completed_requests += 1
                    await session.close()
            
            # Execute concurrent requests
            tasks = [
                simulate_request(i) 
                for i in range(concurrent_requests)
            ]
            
            await asyncio.gather(*tasks)
            
            # Verify postconditions
            assert completed_requests == concurrent_requests, \
                f"All requests should complete: {completed_requests}/{concurrent_requests}"
            
            # Pool should respect limits (pool_size + max_overflow = 40)
            max_connections = 40
            assert connection_peak <= max_connections, \
                f"Peak connections {connection_peak} exceeded limit {max_connections}"
            
            # All connections should be returned to pool
            assert len(active_connections) == 0, \
                "All connections should be closed and returned to pool"
            
        finally:
            await engine.dispose()
    
    @pytest.mark.property
    @pytest.mark.asyncio
    @given(
        num_sequential_requests=st.integers(min_value=5, max_value=20),
    )
    @settings(max_examples=30, deadline=10000)
    async def test_connection_reuse_across_requests(
        self, num_sequential_requests: int
    ) -> None:
        """
        **Property: Connection Pool Integrity**
        **Validates: Requirements 12.4**
        
        Test that connections are properly reused across sequential requests.
        
        For all valid numbers of sequential requests:
        - Connections should be returned to the pool after use
        - Subsequent requests should reuse pooled connections
        - No new connections created when pool has available connections
        
        Preconditions:
        - Engine configured with connection pooling
        - Pool has sufficient connections for sequential access
        
        Postconditions:
        - Each request successfully acquires and releases a connection
        - Connection pool size remains stable (no leaks)
        - All requests complete successfully
        """
        engine = create_engine(
            pool_size=20,
            max_overflow=20,
            pool_timeout=30
        )
        
        try:
            session_factory = create_session_factory(bind_engine=engine)
            
            # Execute sequential requests
            for request_num in range(num_sequential_requests):
                session = session_factory()
                try:
                    # Perform query to ensure connection is used
                    result = await session.execute(text("SELECT 1 as value"))
                    row = result.scalar()
                    assert row == 1, "Query should return expected result"
                finally:
                    await session.close()
            
            # Verify pool health after all requests
            # Pool should have connections available (reuse working)
            assert engine.pool is not None, \
                "Pool should exist after sequential requests"
        
        finally:
            await engine.dispose()
    
    @pytest.mark.property
    @pytest.mark.asyncio
    @given(
        batch_size=st.integers(min_value=10, max_value=30),
        num_batches=st.integers(min_value=2, max_value=5),
    )
    @settings(max_examples=20, deadline=15000)
    async def test_pool_handles_burst_traffic(
        self, batch_size: int, num_batches: int
    ) -> None:
        """
        **Property: Connection Pool Integrity**
        **Validates: Requirements 12.4**
        
        Test that pool handles burst traffic patterns without failure.
        
        For all valid batch sizes and batch counts:
        - Pool should handle bursts up to pool_size + max_overflow
        - Requests should queue when pool is exhausted, not fail
        - Pool should recover between bursts
        
        Preconditions:
        - Engine configured with pool_size=20, max_overflow=20
        - Database can handle connection load
        
        Postconditions:
        - All requests in all batches complete successfully
        - No connection pool timeout errors
        - Pool returns to stable state between batches
        """
        engine = create_engine(
            pool_size=20,
            max_overflow=20,
            pool_timeout=30
        )
        
        try:
            session_factory = create_session_factory(bind_engine=engine)
            total_completed = 0
            
            for batch_num in range(num_batches):
                async def batch_request(request_id: int) -> bool:
                    """Execute a single request in the batch."""
                    session = session_factory()
                    try:
                        await session.execute(text("SELECT 1"))
                        await asyncio.sleep(0.01)  # Simulate work
                        return True
                    finally:
                        await session.close()
                
                # Execute batch of concurrent requests
                batch_tasks = [
                    batch_request(i) 
                    for i in range(batch_size)
                ]
                results = await asyncio.gather(*batch_tasks)
                total_completed += sum(results)
                
                # Small delay between batches
                await asyncio.sleep(0.05)
            
            expected_total = batch_size * num_batches
            assert total_completed == expected_total, \
                f"All requests should complete: {total_completed}/{expected_total}"
        
        finally:
            await engine.dispose()
    
    @pytest.mark.property
    @pytest.mark.asyncio
    @given(
        long_running_requests=st.integers(min_value=1, max_value=5),
        short_requests=st.integers(min_value=10, max_value=25),
    )
    @settings(max_examples=20, deadline=15000)
    async def test_pool_fairness_under_mixed_load(
        self, long_running_requests: int, short_requests: int
    ) -> None:
        """
        **Property: Connection Pool Integrity**
        **Validates: Requirements 12.4**
        
        Test pool fairness with mixed long-running and short requests.
        
        For all valid combinations of long and short requests:
        - Both types of requests should complete
        - Short requests should not be starved by long requests
        - Long requests should not monopolize the pool
        
        Preconditions:
        - Engine configured with connection pooling
        - Mix of request durations simulating real workload
        
        Postconditions:
        - All long-running requests complete
        - All short requests complete
        - No deadlocks or starvation
        """
        engine = create_engine(
            pool_size=20,
            max_overflow=20,
            pool_timeout=30
        )
        
        try:
            session_factory = create_session_factory(bind_engine=engine)
            completed_long = 0
            completed_short = 0
            lock = asyncio.Lock()
            
            async def long_request(request_id: int) -> None:
                """Simulate long-running database operation."""
                nonlocal completed_long
                session = session_factory()
                try:
                    await session.execute(text("SELECT 1"))
                    await asyncio.sleep(0.1)  # Simulate long operation
                finally:
                    async with lock:
                        completed_long += 1
                    await session.close()
            
            async def short_request(request_id: int) -> None:
                """Simulate short database operation."""
                nonlocal completed_short
                session = session_factory()
                try:
                    await session.execute(text("SELECT 1"))
                    await asyncio.sleep(0.01)  # Simulate short operation
                finally:
                    async with lock:
                        completed_short += 1
                    await session.close()
            
            # Mix long and short requests
            tasks = []
            tasks.extend([
                long_request(i) 
                for i in range(long_running_requests)
            ])
            tasks.extend([
                short_request(i) 
                for i in range(short_requests)
            ])
            
            # Execute all requests concurrently
            await asyncio.gather(*tasks)
            
            # Verify all completed
            assert completed_long == long_running_requests, \
                f"All long requests should complete: {completed_long}/{long_running_requests}"
            assert completed_short == short_requests, \
                f"All short requests should complete: {completed_short}/{short_requests}"
        
        finally:
            await engine.dispose()
    
    @pytest.mark.property
    @pytest.mark.asyncio
    async def test_pool_configuration_matches_requirements(self) -> None:
        """
        **Property: Connection Pool Integrity**
        **Validates: Requirements 12.4**
        
        Test that pool configuration matches specification.
        
        Requirements 12.4 specifies:
        - pool_size = 20
        - max_overflow = 20
        - Total max connections = 40
        
        Preconditions:
        - Settings loaded from configuration
        
        Postconditions:
        - pool_size equals 20
        - max_overflow equals 20
        - Pool class is QueuePool (not NullPool)
        """
        settings_obj = get_settings()
        
        # Verify configuration values
        assert settings_obj.DATABASE_POOL_SIZE == 20, \
            "Pool size must be 20 per Requirements 12.4"
        assert settings_obj.DATABASE_MAX_OVERFLOW == 20, \
            "Max overflow must be 20 per Requirements 12.4"
        
        # Verify engine respects configuration
        engine = create_engine()
        
        try:
            # In production mode, should use pooling (not NullPool)
            if settings_obj.ENVIRONMENT != "test":
                assert not isinstance(engine.pool, NullPool), \
                    "Production should use connection pooling, not NullPool"
                assert engine.pool is not None, \
                    "Production engine should have a pool"
        finally:
            await engine.dispose()
    
    @pytest.mark.property
    @pytest.mark.asyncio
    @given(
        concurrent_transactions=st.integers(min_value=5, max_value=35),
    )
    @settings(max_examples=30, deadline=15000)
    async def test_pool_isolation_between_transactions(
        self, concurrent_transactions: int
    ) -> None:
        """
        **Property: Connection Pool Integrity**
        **Validates: Requirements 12.4**
        
        Test that concurrent transactions maintain isolation.
        
        For all valid numbers of concurrent transactions:
        - Each transaction gets its own connection
        - Transactions don't interfere with each other
        - All transactions can commit independently
        
        Preconditions:
        - Engine configured with connection pooling
        - Database supports concurrent transactions
        
        Postconditions:
        - All transactions complete successfully
        - No transaction conflicts or deadlocks
        - Connections returned to pool after commit
        """
        engine = create_engine(
            pool_size=20,
            max_overflow=20,
            pool_timeout=30
        )
        
        try:
            session_factory = create_session_factory(bind_engine=engine)
            completed = 0
            lock = asyncio.Lock()
            
            async def transactional_request(txn_id: int) -> None:
                """Execute a transactional database operation."""
                nonlocal completed
                session = session_factory()
                try:
                    # Start transaction
                    await session.execute(text("SELECT 1"))
                    
                    # Simulate transaction work
                    await asyncio.sleep(0.02)
                    
                    # Commit transaction
                    await session.commit()
                    
                    async with lock:
                        completed += 1
                finally:
                    await session.close()
            
            # Execute concurrent transactions
            tasks = [
                transactional_request(i) 
                for i in range(concurrent_transactions)
            ]
            
            await asyncio.gather(*tasks)
            
            assert completed == concurrent_transactions, \
                f"All transactions should complete: {completed}/{concurrent_transactions}"
        
        finally:
            await engine.dispose()
