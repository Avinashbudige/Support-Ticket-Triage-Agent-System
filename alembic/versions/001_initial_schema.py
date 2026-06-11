"""Initial schema for tickets and triage results

Revision ID: 001_initial_schema
Revises: 
Create Date: 2024-01-15 10:00:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

# revision identifiers, used by Alembic.
revision: str = '001_initial_schema'
down_revision: Union[str, None] = None
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Create tickets, triage_results, and triage_audit_log tables with indexes."""
    
    # Create tickets table
    op.create_table(
        'tickets',
        sa.Column('id', postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column('ticket_id', sa.String(50), nullable=False, unique=True),
        sa.Column('customer_name', sa.String(255), nullable=False),
        sa.Column('customer_tier', sa.String(50), nullable=False),
        sa.Column('ticket_text', sa.Text(), nullable=False),
        sa.Column('channel', sa.String(50), nullable=False),
        sa.Column('created_at', sa.DateTime(timezone=True), nullable=False),
        sa.Column('received_at', sa.DateTime(timezone=True), server_default=sa.text('now()'))
    )
    
    # Create indexes for tickets table
    op.create_index('idx_tickets_ticket_id', 'tickets', ['ticket_id'])
    op.create_index('idx_tickets_customer_tier', 'tickets', ['customer_tier'])
    
    # Create triage_results table
    op.create_table(
        'triage_results',
        sa.Column('id', postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column('ticket_id', postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column('category', sa.String(50), nullable=False),
        sa.Column('priority', sa.String(10), nullable=False),
        sa.Column('queue', sa.String(100), nullable=False),
        sa.Column('summary', sa.Text(), nullable=False),
        sa.Column('confidence', sa.Numeric(4, 3), nullable=False),
        sa.Column('escalate', sa.Boolean(), default=False),
        sa.Column('processed_at', sa.DateTime(timezone=True), server_default=sa.text('now()')),
        sa.Column('model_version', sa.String(50)),
        sa.Column('reasoning', sa.Text()),
        sa.ForeignKeyConstraint(['ticket_id'], ['tickets.id'], ondelete='CASCADE')
    )
    
    # Create indexes for triage_results table
    op.create_index('idx_triage_ticket', 'triage_results', ['ticket_id'])
    op.create_index('idx_triage_queue', 'triage_results', ['queue', 'priority', 'processed_at'])
    op.create_index('idx_triage_escalate', 'triage_results', ['escalate'])
    
    # Create triage_audit_log table
    op.create_table(
        'triage_audit_log',
        sa.Column('id', postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column('ticket_id', postgresql.UUID(as_uuid=True)),
        sa.Column('action', sa.String(100), nullable=False),
        sa.Column('old_values', sa.Text()),
        sa.Column('new_values', sa.Text()),
        sa.Column('performed_by', sa.String(255)),
        sa.Column('performed_at', sa.DateTime(timezone=True), server_default=sa.text('now()')),
        sa.ForeignKeyConstraint(['ticket_id'], ['tickets.id'], ondelete='SET NULL')
    )
    
    # Create index for audit_log table
    op.create_index('idx_audit_ticket', 'triage_audit_log', ['ticket_id'])
    op.create_index('idx_audit_performed_at', 'triage_audit_log', ['performed_at'])


def downgrade() -> None:
    """Drop all tables and indexes."""
    
    # Drop audit_log table
    op.drop_index('idx_audit_performed_at', table_name='triage_audit_log')
    op.drop_index('idx_audit_ticket', table_name='triage_audit_log')
    op.drop_table('triage_audit_log')
    
    # Drop triage_results table
    op.drop_index('idx_triage_escalate', table_name='triage_results')
    op.drop_index('idx_triage_queue', table_name='triage_results')
    op.drop_index('idx_triage_ticket', table_name='triage_results')
    op.drop_table('triage_results')
    
    # Drop tickets table
    op.drop_index('idx_tickets_customer_tier', table_name='tickets')
    op.drop_index('idx_tickets_ticket_id', table_name='tickets')
    op.drop_table('tickets')
