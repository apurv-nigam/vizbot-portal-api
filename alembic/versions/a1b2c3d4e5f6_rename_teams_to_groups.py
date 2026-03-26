"""rename teams to groups

Revision ID: a1b2c3d4e5f6
Revises: 687fc72b11aa
Create Date: 2026-03-25

"""
from typing import Sequence, Union

from alembic import op


revision: str = 'a1b2c3d4e5f6'
down_revision: Union[str, None] = '687fc72b11aa'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # 1. Rename teams table to groups
    op.rename_table('teams', 'groups')

    # 2. Rename team_members table to group_members
    op.rename_table('team_members', 'group_members')

    # 3. In group_members: rename team_id to group_id
    # Drop old FK and index first
    op.drop_constraint('team_members_team_id_fkey', 'group_members', type_='foreignkey')
    op.drop_index('ix_team_members_team_id', table_name='group_members')
    op.drop_constraint('team_members_team_id_user_id_key', 'group_members', type_='unique')
    # Rename column
    op.alter_column('group_members', 'team_id', new_column_name='group_id')
    # Re-create FK, index, unique constraint
    op.create_foreign_key('fk_group_members_group_id', 'group_members', 'groups', ['group_id'], ['id'], ondelete='CASCADE')
    op.create_index('ix_group_members_group_id', 'group_members', ['group_id'])
    op.create_unique_constraint('uq_group_members_group_id_user_id', 'group_members', ['group_id', 'user_id'])

    # 4. In sites: rename team_id to group_id
    op.drop_constraint('fk_sites_team_id_teams', 'sites', type_='foreignkey')
    op.drop_index('ix_sites_team_id', table_name='sites')
    op.alter_column('sites', 'team_id', new_column_name='group_id')
    op.create_foreign_key('fk_sites_group_id', 'sites', 'groups', ['group_id'], ['id'], ondelete='SET NULL')
    op.create_index('ix_sites_group_id', 'sites', ['group_id'])

    # 5. In groups: update self-referencing FK for parent_id
    op.drop_constraint('teams_parent_id_fkey', 'groups', type_='foreignkey')
    op.create_foreign_key('fk_groups_parent_id', 'groups', 'groups', ['parent_id'], ['id'])


def downgrade() -> None:
    # Reverse: groups back to teams
    op.drop_constraint('fk_groups_parent_id', 'groups', type_='foreignkey')
    op.create_foreign_key('teams_parent_id_fkey', 'groups', 'groups', ['parent_id'], ['id'])

    op.drop_index('ix_sites_group_id', table_name='sites')
    op.drop_constraint('fk_sites_group_id', 'sites', type_='foreignkey')
    op.alter_column('sites', 'group_id', new_column_name='team_id')
    op.create_foreign_key('fk_sites_team_id_teams', 'sites', 'groups', ['team_id'], ['id'], ondelete='CASCADE')
    op.create_index('ix_sites_team_id', 'sites', ['team_id'])

    op.drop_constraint('uq_group_members_group_id_user_id', 'group_members', type_='unique')
    op.drop_index('ix_group_members_group_id', table_name='group_members')
    op.drop_constraint('fk_group_members_group_id', 'group_members', type_='foreignkey')
    op.alter_column('group_members', 'group_id', new_column_name='team_id')
    op.create_foreign_key('team_members_team_id_fkey', 'group_members', 'groups', ['team_id'], ['id'], ondelete='CASCADE')
    op.create_index('ix_team_members_team_id', 'group_members', ['team_id'])
    op.create_unique_constraint('team_members_team_id_user_id_key', 'group_members', ['team_id', 'user_id'])

    op.rename_table('group_members', 'team_members')
    op.rename_table('groups', 'teams')
