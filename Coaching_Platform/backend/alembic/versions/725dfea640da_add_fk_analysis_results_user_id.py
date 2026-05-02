from alembic import op

# revision identifiers, used by Alembic.
revision = "725dfea640da"
down_revision = "b4296c5cf6df"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_foreign_key(
        "fk_analysis_results_user_id_users",
        "analysis_results",
        "users",
        ["user_id"],
        ["user_id"],
    )


def downgrade() -> None:
    op.drop_constraint(
        "fk_analysis_results_user_id_users",
        "analysis_results",
        type_="foreignkey",
    )
