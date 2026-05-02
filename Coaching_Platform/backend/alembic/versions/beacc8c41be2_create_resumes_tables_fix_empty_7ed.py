"""create resumes tables (fix empty 7ed)

Revision ID: beacc8c41be2
Revises: b8c9335e1f22
Create Date: 2026-02-02 07:10:09.119058

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = 'beacc8c41be2'
down_revision: Union[str, Sequence[str], None] = 'b8c9335e1f22'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Upgrade schema."""
    pass


def downgrade() -> None:
    """Downgrade schema."""
    pass
