"""add deleted_jobs: a copy of every job that gets deleted

Revision ID: d4e8f1a27c93
Revises: c7a91e42d5b8
Create Date: 2026-12-20

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql


revision: str = 'd4e8f1a27c93'
down_revision: Union[str, None] = 'c7a91e42d5b8'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        'deleted_jobs',
        sa.Column('id', sa.Uuid(), primary_key=True),
        sa.Column('org_id', sa.Uuid(), nullable=False),
        sa.Column('title', sa.String(255), nullable=False),
        sa.Column('data', postgresql.JSONB(), nullable=False),
        sa.Column('deleted_by', sa.Uuid(), nullable=False),
        sa.Column('deleted_at', sa.DateTime(), nullable=False, server_default=sa.func.now()),
    )
    op.create_index('ix_deleted_jobs_org_id', 'deleted_jobs', ['org_id'])


def downgrade() -> None:
    op.drop_index('ix_deleted_jobs_org_id', table_name='deleted_jobs')
    op.drop_table('deleted_jobs')
