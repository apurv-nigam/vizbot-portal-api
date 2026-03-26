"""add asset_type capture_config to projects and create jobs table

Revision ID: b4822f453b0b
Revises: 0658b841f4f3
Create Date: 2026-03-11 13:10:46.401084

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

# revision identifiers, used by Alembic.
revision: str = 'b4822f453b0b'
down_revision: Union[str, None] = '0658b841f4f3'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # Create jobs table
    op.create_table('jobs',
    sa.Column('id', sa.Uuid(), nullable=False),
    sa.Column('project_id', sa.Uuid(), nullable=False),
    sa.Column('org_id', sa.Uuid(), nullable=False),
    sa.Column('title', sa.String(length=255), nullable=False),
    sa.Column('status', sa.String(length=50), nullable=False),
    sa.Column('assigned_to', sa.Uuid(), nullable=False),
    sa.Column('due_date', sa.DateTime(), nullable=True),
    sa.Column('location', sa.Text(), nullable=True),
    sa.Column('instructions', sa.Text(), nullable=True),
    sa.Column('submissions', postgresql.JSONB(astext_type=sa.Text()), nullable=True),
    sa.Column('created_by', sa.Uuid(), nullable=False),
    sa.Column('created_at', sa.DateTime(), nullable=False),
    sa.Column('updated_at', sa.DateTime(), nullable=False),
    sa.ForeignKeyConstraint(['assigned_to'], ['users.id'], ),
    sa.ForeignKeyConstraint(['created_by'], ['users.id'], ),
    sa.ForeignKeyConstraint(['project_id'], ['projects.id'], ondelete='CASCADE'),
    sa.PrimaryKeyConstraint('id')
    )
    op.create_index(op.f('ix_jobs_assigned_to'), 'jobs', ['assigned_to'], unique=False)
    op.create_index(op.f('ix_jobs_org_id'), 'jobs', ['org_id'], unique=False)
    op.create_index(op.f('ix_jobs_project_id'), 'jobs', ['project_id'], unique=False)

    # Add new columns to projects
    op.add_column('projects', sa.Column('asset_type', sa.String(length=50), server_default='image', nullable=False))
    op.add_column('projects', sa.Column('capture_config', postgresql.JSONB(astext_type=sa.Text()), nullable=True))

    # Convert created_by from auth0_id (VARCHAR) to user_id (UUID)
    # First update existing rows to map auth0_id → user.id
    op.execute("""
        UPDATE projects SET created_by = u.id::text
        FROM users u WHERE projects.created_by = u.auth0_id
    """)
    # Delete any projects where created_by couldn't be mapped
    op.execute("""
        DELETE FROM projects WHERE created_by NOT IN (SELECT id::text FROM users)
    """)
    # Now alter the column type
    op.alter_column('projects', 'created_by',
               existing_type=sa.VARCHAR(length=255),
               type_=sa.Uuid(),
               existing_nullable=False,
               postgresql_using='created_by::uuid')
    op.create_foreign_key('fk_projects_created_by_users', 'projects', 'users', ['created_by'], ['id'])


def downgrade() -> None:
    op.drop_constraint('fk_projects_created_by_users', 'projects', type_='foreignkey')
    op.alter_column('projects', 'created_by',
               existing_type=sa.Uuid(),
               type_=sa.VARCHAR(length=255),
               existing_nullable=False)
    op.drop_column('projects', 'capture_config')
    op.drop_column('projects', 'asset_type')
    op.drop_index(op.f('ix_jobs_project_id'), table_name='jobs')
    op.drop_index(op.f('ix_jobs_org_id'), table_name='jobs')
    op.drop_index(op.f('ix_jobs_assigned_to'), table_name='jobs')
    op.drop_table('jobs')
