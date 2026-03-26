"""rename projects to workflows

Revision ID: b2c3d4e5f6a7
Revises: a1b2c3d4e5f6
Create Date: 2026-03-25

"""
from typing import Sequence, Union

from alembic import op


revision: str = 'b2c3d4e5f6a7'
down_revision: Union[str, None] = 'a1b2c3d4e5f6'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # 1. Rename projects table to workflows
    op.rename_table('projects', 'workflows')

    # 2. In jobs: rename project_id to workflow_id
    op.drop_index('ix_jobs_project_id', table_name='jobs')
    op.drop_constraint('jobs_project_id_fkey', 'jobs', type_='foreignkey')
    op.alter_column('jobs', 'project_id', new_column_name='workflow_id')
    op.create_foreign_key('fk_jobs_workflow_id', 'jobs', 'workflows', ['workflow_id'], ['id'], ondelete='CASCADE')
    op.create_index('ix_jobs_workflow_id', 'jobs', ['workflow_id'])

    # 3. In images: rename project_id to workflow_id
    op.drop_index('ix_images_project_id', table_name='images')
    op.drop_constraint('images_project_id_fkey', 'images', type_='foreignkey')
    op.alter_column('images', 'project_id', new_column_name='workflow_id')
    op.create_foreign_key('fk_images_workflow_id', 'images', 'workflows', ['workflow_id'], ['id'], ondelete='CASCADE')
    op.create_index('ix_images_workflow_id', 'images', ['workflow_id'])


def downgrade() -> None:
    # Images
    op.drop_index('ix_images_workflow_id', table_name='images')
    op.drop_constraint('fk_images_workflow_id', 'images', type_='foreignkey')
    op.alter_column('images', 'workflow_id', new_column_name='project_id')
    op.create_foreign_key('images_project_id_fkey', 'images', 'workflows', ['project_id'], ['id'], ondelete='CASCADE')
    op.create_index('ix_images_project_id', 'images', ['project_id'])

    # Jobs
    op.drop_index('ix_jobs_workflow_id', table_name='jobs')
    op.drop_constraint('fk_jobs_workflow_id', 'jobs', type_='foreignkey')
    op.alter_column('jobs', 'workflow_id', new_column_name='project_id')
    op.create_foreign_key('jobs_project_id_fkey', 'jobs', 'workflows', ['project_id'], ['id'], ondelete='CASCADE')
    op.create_index('ix_jobs_project_id', 'jobs', ['project_id'])

    op.rename_table('workflows', 'projects')
