"""encrypted personal data consent and security log

Revision ID: 2442ca885f1e
Revises: 7c1d0a4be352
"""
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

from alembic import op

revision = '2442ca885f1e'
down_revision = '7c1d0a4be352'
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table('consents',
    sa.Column('user_id', sa.BigInteger(), nullable=True),
    sa.Column('subject', sa.String(length=64), nullable=False),
    sa.Column('purpose', sa.String(length=30), nullable=False),
    sa.Column('granted', sa.Boolean(), nullable=False),
    sa.Column('notice_version', sa.String(length=20), nullable=False),
    sa.Column('source', sa.String(length=30), nullable=False),
    sa.Column('ip', postgresql.INET(), nullable=True),
    sa.Column('id', sa.BigInteger(), nullable=False),
    sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.Column('updated_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.ForeignKeyConstraint(['user_id'], ['users.id'], name=op.f('fk_consents_user_id'), ondelete='SET NULL'),
    sa.PrimaryKeyConstraint('id', name=op.f('pk_consents'))
    )
    op.create_index(op.f('ix_consents_created_at'), 'consents', ['created_at'], unique=False)
    op.create_index(op.f('ix_consents_subject'), 'consents', ['subject'], unique=False)
    op.create_index(op.f('ix_consents_user_id'), 'consents', ['user_id'], unique=False)
    op.create_table('security_events',
    sa.Column('kind', sa.String(length=40), nullable=False),
    sa.Column('level', sa.String(length=8), nullable=False),
    sa.Column('ip', postgresql.INET(), nullable=True),
    sa.Column('user_id', sa.BigInteger(), nullable=True),
    sa.Column('path', sa.String(length=200), nullable=False),
    sa.Column('detail', sa.String(length=200), nullable=False),
    sa.Column('request_id', sa.String(length=16), nullable=False),
    sa.Column('id', sa.BigInteger(), nullable=False),
    sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.Column('updated_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.ForeignKeyConstraint(['user_id'], ['users.id'], name=op.f('fk_security_events_user_id'), ondelete='SET NULL'),
    sa.PrimaryKeyConstraint('id', name=op.f('pk_security_events'))
    )
    op.create_index(op.f('ix_security_events_created_at'), 'security_events', ['created_at'], unique=False)
    op.create_index(op.f('ix_security_events_ip'), 'security_events', ['ip'], unique=False)
    op.create_index(op.f('ix_security_events_kind'), 'security_events', ['kind'], unique=False)
    op.create_index(op.f('ix_security_events_user_id'), 'security_events', ['user_id'], unique=False)
    op.alter_column('addresses', 'phone',
               existing_type=sa.VARCHAR(length=15),
               type_=sa.Text(),
               existing_nullable=False)
    op.alter_column('addresses', 'line1',
               existing_type=sa.VARCHAR(length=200),
               type_=sa.Text(),
               existing_nullable=False)
    op.alter_column('addresses', 'line2',
               existing_type=sa.VARCHAR(length=200),
               type_=sa.Text(),
               existing_nullable=False)
    op.add_column('auth_tokens', sa.Column('tries', sa.Integer(), server_default='0', nullable=False))
    op.add_column('auth_tokens', sa.Column('data', sa.Text(), server_default='', nullable=False))
    op.alter_column('notifications', 'link',
               existing_type=sa.VARCHAR(length=500),
               type_=sa.Text(),
               existing_nullable=False)
    op.add_column('orders', sa.Column('phone_key', sa.String(length=32), nullable=True))
    op.alter_column('orders', 'phone',
               existing_type=sa.VARCHAR(length=15),
               type_=sa.Text(),
               existing_nullable=False)
    op.create_index(op.f('ix_orders_phone_key'), 'orders', ['phone_key'], unique=False)
    op.add_column('products', sa.Column('importer', sa.Text(), server_default='', nullable=False))
    op.add_column('products', sa.Column('net_quantity', sa.String(length=60), server_default='', nullable=False))
    op.create_index(op.f('ix_products_country_of_origin'), 'products', ['country_of_origin'], unique=False)
    op.alter_column('quotations', 'phone',
               existing_type=sa.VARCHAR(length=15),
               type_=sa.Text(),
               existing_nullable=False)
    op.add_column('sessions', sa.Column('last_seen_at', sa.DateTime(timezone=True), nullable=True))
    op.add_column('support_tickets', sa.Column('answer_by', sa.DateTime(timezone=True), nullable=True))
    op.add_column('support_tickets', sa.Column('solve_by', sa.DateTime(timezone=True), nullable=True))
    op.add_column('support_tickets', sa.Column('answered_at', sa.DateTime(timezone=True), nullable=True))
    op.add_column('users', sa.Column('phone_key', sa.String(length=32), nullable=True))
    op.add_column('users', sa.Column('phone_verified_at', sa.DateTime(timezone=True), nullable=True))
    op.add_column('users', sa.Column('recovery_codes', postgresql.JSONB(astext_type=sa.Text()), server_default=sa.text("'[]'::jsonb"), nullable=False))
    op.add_column('users', sa.Column('last_active_at', sa.DateTime(timezone=True), nullable=True))
    op.add_column('users', sa.Column('erase_after', sa.DateTime(timezone=True), nullable=True))
    op.add_column('users', sa.Column('erased_at', sa.DateTime(timezone=True), nullable=True))
    op.alter_column('users', 'phone',
               existing_type=sa.VARCHAR(length=15),
               type_=sa.Text(),
               existing_nullable=True)
    op.alter_column('users', 'totp_secret',
               existing_type=sa.VARCHAR(length=64),
               type_=sa.Text(),
               existing_nullable=True)
    op.create_index(op.f('ix_users_phone_key'), 'users', ['phone_key'], unique=False)
    op.execute("CREATE TRIGGER consents_append_only BEFORE UPDATE OR DELETE ON consents FOR EACH ROW EXECUTE FUNCTION reject_change()")
    op.execute("UPDATE support_tickets SET answer_by = created_at + interval '48 hours' WHERE status = 'open'")
    # What is already stored gets the same protection as what comes next, and the policy pages get their full text.
    from app.security.vault import reseal, reseal_files
    from app.seed.policies import install
    reseal(op.get_bind())
    reseal_files()
    install(op.get_bind())


def downgrade() -> None:
    from app.security.vault import reseal
    reseal(op.get_bind(), undo=True)
    op.drop_index(op.f('ix_users_phone_key'), table_name='users')
    op.alter_column('users', 'totp_secret',
               existing_type=sa.Text(),
               type_=sa.VARCHAR(length=64),
               existing_nullable=True)
    op.alter_column('users', 'phone',
               existing_type=sa.Text(),
               type_=sa.VARCHAR(length=15),
               existing_nullable=True)
    op.drop_column('users', 'erased_at')
    op.drop_column('users', 'erase_after')
    op.drop_column('users', 'last_active_at')
    op.drop_column('users', 'recovery_codes')
    op.drop_column('users', 'phone_verified_at')
    op.drop_column('users', 'phone_key')
    op.drop_column('support_tickets', 'answered_at')
    op.drop_column('support_tickets', 'solve_by')
    op.drop_column('support_tickets', 'answer_by')
    op.drop_column('sessions', 'last_seen_at')
    op.alter_column('quotations', 'phone',
               existing_type=sa.Text(),
               type_=sa.VARCHAR(length=15),
               existing_nullable=False)
    op.drop_index(op.f('ix_products_country_of_origin'), table_name='products')
    op.drop_column('products', 'net_quantity')
    op.drop_column('products', 'importer')
    op.drop_index(op.f('ix_orders_phone_key'), table_name='orders')
    op.alter_column('orders', 'phone',
               existing_type=sa.Text(),
               type_=sa.VARCHAR(length=15),
               existing_nullable=False)
    op.drop_column('orders', 'phone_key')
    op.alter_column('notifications', 'link',
               existing_type=sa.Text(),
               type_=sa.VARCHAR(length=500),
               existing_nullable=False)
    op.drop_column('auth_tokens', 'data')
    op.drop_column('auth_tokens', 'tries')
    op.alter_column('addresses', 'line2',
               existing_type=sa.Text(),
               type_=sa.VARCHAR(length=200),
               existing_nullable=False)
    op.alter_column('addresses', 'line1',
               existing_type=sa.Text(),
               type_=sa.VARCHAR(length=200),
               existing_nullable=False)
    op.alter_column('addresses', 'phone',
               existing_type=sa.Text(),
               type_=sa.VARCHAR(length=15),
               existing_nullable=False)
    op.drop_index(op.f('ix_security_events_user_id'), table_name='security_events')
    op.drop_index(op.f('ix_security_events_kind'), table_name='security_events')
    op.drop_index(op.f('ix_security_events_ip'), table_name='security_events')
    op.drop_index(op.f('ix_security_events_created_at'), table_name='security_events')
    op.drop_table('security_events')
    op.drop_index(op.f('ix_consents_user_id'), table_name='consents')
    op.drop_index(op.f('ix_consents_subject'), table_name='consents')
    op.drop_index(op.f('ix_consents_created_at'), table_name='consents')
    op.drop_table('consents')
