"""add site inventory: asset_types, site_assets, address and remarks on sites

Revision ID: c7a91e42d5b8
Revises: 319fe67e54d8
Create Date: 2026-12-17

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = 'c7a91e42d5b8'
down_revision: Union[str, None] = '319fe67e54d8'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column('sites', sa.Column('address', sa.Text(), nullable=True))
    op.add_column('sites', sa.Column('remarks', sa.Text(), nullable=True))

    op.create_table(
        'asset_types',
        sa.Column('id', sa.Uuid(), primary_key=True),
        sa.Column('org_id', sa.Uuid(), nullable=False),
        sa.Column('category', sa.String(100), nullable=False),
        sa.Column('make', sa.String(100), nullable=True),
        sa.Column('capacity', sa.Numeric(10, 2), nullable=True),
        sa.Column('unit', sa.String(20), nullable=True),
        sa.Column('created_at', sa.DateTime(), nullable=False, server_default=sa.func.now()),
    )
    op.create_index('ix_asset_types_org_id', 'asset_types', ['org_id'])
    # NULL make/capacity must still count as equal, so the same model cannot be added twice.
    op.execute(
        "CREATE UNIQUE INDEX uq_asset_types_model ON asset_types "
        "(org_id, category, coalesce(make, ''), coalesce(capacity, -1), coalesce(unit, ''))"
    )

    op.create_table(
        'site_assets',
        sa.Column('id', sa.Uuid(), primary_key=True),
        sa.Column('site_id', sa.Uuid(), sa.ForeignKey('sites.id', ondelete='CASCADE'), nullable=False),
        sa.Column('asset_type_id', sa.Uuid(), sa.ForeignKey('asset_types.id', ondelete='RESTRICT'), nullable=False),
        sa.Column('quantity', sa.Integer(), nullable=False),
        sa.Column('created_at', sa.DateTime(), nullable=False, server_default=sa.func.now()),
        sa.Column('updated_at', sa.DateTime(), nullable=False, server_default=sa.func.now()),
        sa.UniqueConstraint('site_id', 'asset_type_id', name='uq_site_assets_site_type'),
        sa.CheckConstraint('quantity > 0', name='ck_site_assets_quantity_positive'),
    )
    op.create_index('ix_site_assets_site_id', 'site_assets', ['site_id'])
    op.create_index('ix_site_assets_asset_type_id', 'site_assets', ['asset_type_id'])


def downgrade() -> None:
    op.drop_table('site_assets')
    op.drop_table('asset_types')
    op.drop_column('sites', 'remarks')
    op.drop_column('sites', 'address')
