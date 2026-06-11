#!/usr/bin/env python3
"""Initialize database with tables and migrations.

This script provides a convenient way to set up the database for development.

Usage:
    python scripts/init_database.py              # Run migrations
    python scripts/init_database.py --reset      # Drop all and recreate
    python scripts/init_database.py --check      # Check connection only
"""
import argparse
import asyncio
import sys
from pathlib import Path

# Add project root to path
project_root = Path(__file__).parent.parent
sys.path.insert(0, str(project_root))

from config.database import (
    check_db_connection,
    init_db,
    drop_db,
    engine,
)
from config.settings import get_settings


async def check_connection() -> bool:
    """Check if database connection is working."""
    print("Checking database connection...")
    connected = await check_db_connection()
    
    if connected:
        print("✓ Database connection successful")
        return True
    else:
        print("✗ Database connection failed")
        print("\nPlease verify:")
        print("  1. PostgreSQL is running")
        print("  2. DATABASE_URL is correct in .env")
        print("  3. Database exists and credentials are valid")
        return False


async def reset_database() -> None:
    """Drop all tables and recreate them."""
    print("\n⚠️  WARNING: This will DROP ALL TABLES and DATA!")
    response = input("Are you sure? Type 'yes' to continue: ")
    
    if response.lower() != 'yes':
        print("Aborted.")
        return
    
    print("\nDropping all tables...")
    await drop_db()
    print("✓ All tables dropped")
    
    print("\nCreating tables from ORM models...")
    await init_db()
    print("✓ Tables created successfully")


async def init_with_migrations() -> None:
    """Initialize database using Alembic migrations."""
    print("\nTo apply migrations, run:")
    print("  alembic upgrade head")
    print("\nOr to use ORM-based initialization (dev/test only):")
    print("  python scripts/init_database.py --orm")


async def init_with_orm() -> None:
    """Initialize database using ORM (for dev/test only)."""
    print("\nCreating tables from ORM models...")
    await init_db()
    print("✓ Tables created successfully")
    
    print("\n⚠️  Note: In production, use Alembic migrations instead:")
    print("  alembic upgrade head")


async def show_database_info() -> None:
    """Display database configuration information."""
    settings = get_settings()
    
    print("\n" + "=" * 60)
    print("Database Configuration")
    print("=" * 60)
    
    # Mask password in URL for display
    url = settings.DATABASE_URL
    if '@' in url:
        protocol, rest = url.split('://', 1)
        if '@' in rest:
            creds, host = rest.split('@', 1)
            if ':' in creds:
                user, _ = creds.split(':', 1)
                url = f"{protocol}://{user}:****@{host}"
    
    print(f"Database URL:       {url}")
    print(f"Pool Size:          {settings.DATABASE_POOL_SIZE}")
    print(f"Max Overflow:       {settings.DATABASE_MAX_OVERFLOW}")
    print(f"Pool Timeout:       {settings.DATABASE_POOL_TIMEOUT}s")
    print(f"Echo SQL:           {settings.DATABASE_ECHO}")
    print(f"Environment:        {settings.ENVIRONMENT}")
    print("=" * 60)


async def main() -> int:
    """Main entry point."""
    parser = argparse.ArgumentParser(
        description="Initialize database for Support Ticket Triage Agent"
    )
    parser.add_argument(
        '--reset',
        action='store_true',
        help='Drop all tables and recreate (DESTRUCTIVE)'
    )
    parser.add_argument(
        '--check',
        action='store_true',
        help='Only check database connection'
    )
    parser.add_argument(
        '--orm',
        action='store_true',
        help='Initialize using ORM instead of migrations (dev/test only)'
    )
    parser.add_argument(
        '--info',
        action='store_true',
        help='Show database configuration information'
    )
    
    args = parser.parse_args()
    
    # Show info if requested
    if args.info:
        await show_database_info()
    
    # Check connection
    connected = await check_connection()
    if not connected:
        return 1
    
    # Execute requested action
    if args.check:
        # Only checking connection, already done above
        return 0
    elif args.reset:
        await reset_database()
        return 0
    elif args.orm:
        await init_with_orm()
        return 0
    else:
        await init_with_migrations()
        return 0


if __name__ == "__main__":
    try:
        exit_code = asyncio.run(main())
        sys.exit(exit_code)
    except KeyboardInterrupt:
        print("\n\nInterrupted by user")
        sys.exit(130)
    except Exception as e:
        print(f"\n✗ Error: {e}", file=sys.stderr)
        import traceback
        traceback.print_exc()
        sys.exit(1)
    finally:
        # Ensure engine is disposed
        asyncio.run(engine.dispose())
