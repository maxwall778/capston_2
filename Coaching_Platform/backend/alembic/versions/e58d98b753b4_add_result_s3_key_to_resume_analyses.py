"""add result_s3_key to resume_analyses

Revision ID: e58d98b753b4
Revises: d2f2dcbcdc29
Create Date: 2026-02-03 08:20:50.855859

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = 'e58d98b753b4'
down_revision: Union[str, Sequence[str], None] = 'd2f2dcbcdc29'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None



def upgrade() -> None:
    op.add_column(
        "resume_analyses",
        sa.Column("result_s3_key", sa.String(length=1024), nullable=False)
    )

def downgrade() -> None:
    op.drop_column("resume_analyses", "result_s3_key")

