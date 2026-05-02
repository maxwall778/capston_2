"""drop job postings tables

Revision ID: f4badfa8d1dd
Revises: 7ed823cea1cb
Create Date: 2026-02-02 06:44:11.663397

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = 'f4badfa8d1dd'
down_revision: Union[str, Sequence[str], None] = '7ed823cea1cb'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.drop_table("job_postings_skills")
    op.drop_table("analysis_results")
    op.drop_table("job_postings_raw")


def downgrade() -> None:
    """Downgrade schema."""
    pass
