"""Database session and connection management.

DEPRECATED: Use config.database instead.
This module is kept for backward compatibility.
"""
from config.database import (
    engine,
    AsyncSessionLocal,
    get_session,
    init_db,
    drop_db,
    check_db_connection,
    create_engine,
    create_session_factory
)

__all__ = [
    "engine",
    "AsyncSessionLocal",
    "get_session",
    "init_db",
    "drop_db",
    "check_db_connection",
    "create_engine",
    "create_session_factory"
]
