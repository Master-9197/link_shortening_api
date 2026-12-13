"""fixed mistake provider_user_id

Revision ID: 14ddb3c98b1a
Revises: 667c71d64dc1
Create Date: 2026-12-12 15:12:06.261697

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = '14ddb3c98b1a'
down_revision: Union[str, Sequence[str], None] = '10c446095751'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.alter_column(
        "oauth_accounts",
        "provide_user_id",
        new_column_name="provider_user_id",
    )
    op.drop_constraint(op.f('oauth_accounts_provider_provide_user_id_key'), 'oauth_accounts', type_='unique')
    op.create_unique_constraint(None, 'oauth_accounts', ['provider', 'provider_user_id'])


def downgrade() -> None:
    op.alter_column(
        "oauth_accounts",
        "provider_user_id",
        new_column_name="provide_user_id",
    )
    op.drop_constraint(None, 'oauth_accounts', type_='unique')
    op.create_unique_constraint(op.f('oauth_accounts_provider_provide_user_id_key'), 'oauth_accounts', ['provider', 'provide_user_id'], postgresql_nulls_not_distinct=False)
