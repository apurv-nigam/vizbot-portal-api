"""add teams and team_members, change sites project_id to team_id

Revision ID: c5d62c56e36f
Revises: 83e9c03624b4
Create Date: 2026-03-21 17:33:42.915801

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = 'c5d62c56e36f'
down_revision: Union[str, None] = '83e9c03624b4'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # 1. Create teams table
    op.create_table('teams',
        sa.Column('id', sa.Uuid(), nullable=False),
        sa.Column('org_id', sa.Uuid(), nullable=False),
        sa.Column('name', sa.String(length=255), nullable=False),
        sa.Column('created_by', sa.Uuid(), nullable=False),
        sa.Column('created_at', sa.DateTime(), nullable=False),
        sa.Column('updated_at', sa.DateTime(), nullable=False),
        sa.ForeignKeyConstraint(['created_by'], ['users.id']),
        sa.PrimaryKeyConstraint('id')
    )
    op.create_index(op.f('ix_teams_org_id'), 'teams', ['org_id'], unique=False)

    # 2. Create team_members table
    op.create_table('team_members',
        sa.Column('id', sa.Uuid(), nullable=False),
        sa.Column('team_id', sa.Uuid(), nullable=False),
        sa.Column('user_id', sa.Uuid(), nullable=False),
        sa.Column('role', sa.String(length=50), nullable=False),
        sa.Column('added_at', sa.DateTime(), nullable=False),
        sa.ForeignKeyConstraint(['team_id'], ['teams.id'], ondelete='CASCADE'),
        sa.ForeignKeyConstraint(['user_id'], ['users.id']),
        sa.PrimaryKeyConstraint('id'),
        sa.UniqueConstraint('team_id', 'user_id')
    )
    op.create_index(op.f('ix_team_members_team_id'), 'team_members', ['team_id'], unique=False)
    op.create_index(op.f('ix_team_members_user_id'), 'team_members', ['user_id'], unique=False)

    # 3. Add team_id as nullable first
    op.add_column('sites', sa.Column('team_id', sa.Uuid(), nullable=True))

    # 4. For existing sites, create a default team per org and assign
    op.execute("""
        INSERT INTO teams (id, org_id, name, created_by, created_at, updated_at)
        SELECT DISTINCT
            gen_random_uuid(),
            s.org_id,
            'Default Team',
            (SELECT u.id FROM users u JOIN org_members om ON om.user_id = u.id WHERE om.org_id = s.org_id LIMIT 1),
            NOW(),
            NOW()
        FROM sites s
        WHERE NOT EXISTS (SELECT 1 FROM teams t WHERE t.org_id = s.org_id)
    """)
    op.execute("""
        UPDATE sites SET team_id = t.id
        FROM teams t
        WHERE sites.org_id = t.org_id AND sites.team_id IS NULL
    """)

    # 5. Now make team_id NOT NULL
    op.alter_column('sites', 'team_id', nullable=False)

    # 6. Swap indexes and foreign keys
    op.drop_index(op.f('ix_sites_project_id'), table_name='sites')
    op.create_index(op.f('ix_sites_team_id'), 'sites', ['team_id'], unique=False)
    op.drop_constraint('sites_project_id_fkey', 'sites', type_='foreignkey')
    op.create_foreign_key('fk_sites_team_id_teams', 'sites', 'teams', ['team_id'], ['id'], ondelete='CASCADE')
    op.drop_column('sites', 'project_id')


def downgrade() -> None:
    op.add_column('sites', sa.Column('project_id', sa.UUID(), autoincrement=False, nullable=True))
    op.drop_constraint('fk_sites_team_id_teams', 'sites', type_='foreignkey')
    op.drop_index(op.f('ix_sites_team_id'), table_name='sites')
    op.create_index(op.f('ix_sites_project_id'), 'sites', ['project_id'], unique=False)
    op.drop_column('sites', 'team_id')
    op.drop_index(op.f('ix_team_members_user_id'), table_name='team_members')
    op.drop_index(op.f('ix_team_members_team_id'), table_name='team_members')
    op.drop_table('team_members')
    op.drop_index(op.f('ix_teams_org_id'), table_name='teams')
    op.drop_table('teams')
