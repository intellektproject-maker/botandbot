"""project parts without a product

Revision ID: 7c1d0a4be352
Revises: 52852a6fe61b
"""
import sqlalchemy as sa

from alembic import op

revision = '7c1d0a4be352'
down_revision = '52852a6fe61b'
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column('project_template_items', sa.Column('name', sa.String(length=240), server_default='', nullable=False))
    op.alter_column('project_template_items', 'variant_id', existing_type=sa.INTEGER(), nullable=True)


def downgrade() -> None:
    op.execute('DELETE FROM project_template_items WHERE variant_id IS NULL')
    op.alter_column('project_template_items', 'variant_id', existing_type=sa.INTEGER(), nullable=False)
    op.drop_column('project_template_items', 'name')
