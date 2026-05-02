"""create resumes and resume_analyses tables

Revision ID: d2f2dcbcdc29
Revises: beacc8c41be2
Create Date: 2026-02-02 07:24:58.615968

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

# revision identifiers, used by Alembic.
revision: str = 'd2f2dcbcdc29'
down_revision: Union[str, Sequence[str], None] = 'beacc8c41be2'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "resumes",
        sa.Column("resume_id", sa.Integer(), primary_key=True, autoincrement=True),
        sa.Column("user_id", sa.String(length=15), sa.ForeignKey("users.user_id", ondelete="CASCADE"), nullable=False),
        sa.Column("original_filename", sa.String(length=255), nullable=False),
        sa.Column("pdf_s3_key", sa.String(length=1024), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
    )
    op.create_index("ix_resumes_resume_id", "resumes", ["resume_id"])
    op.create_index("ix_resumes_user_id", "resumes", ["user_id"])

    op.create_table(
        "resume_analyses",
        sa.Column("analysis_id", sa.Integer(), primary_key=True, autoincrement=True),
        sa.Column("resume_id", sa.Integer(), sa.ForeignKey("resumes.resume_id", ondelete="CASCADE"), nullable=False),
        sa.Column("result_json", postgresql.JSONB(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
    )
    op.create_index("ix_resume_analyses_analysis_id", "resume_analyses", ["analysis_id"])
    op.create_index("ix_resume_analyses_resume_id", "resume_analyses", ["resume_id"])

def downgrade() -> None:
    op.drop_index("ix_resume_analyses_resume_id", table_name="resume_analyses")
    op.drop_index("ix_resume_analyses_analysis_id", table_name="resume_analyses")
    op.drop_table("resume_analyses")
    op.drop_index("ix_resumes_user_id", table_name="resumes")
    op.drop_index("ix_resumes_resume_id", table_name="resumes")
    op.drop_table("resumes")
