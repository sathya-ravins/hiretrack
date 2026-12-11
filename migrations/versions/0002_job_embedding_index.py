"""HNSW index for job post similarity

Revision ID: 0002
Revises: 0001
"""

from collections.abc import Sequence

from alembic import op

revision: str = "0002"
down_revision: str | None = "0001"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    # Cosine distance, to match the <=> operator the similar-applications query uses.
    # One user has hundreds of rows, where a sequential scan is as fast; the index is
    # for the shared table as the number of users grows.
    op.create_index(
        "applications_job_embedding_hnsw",
        "applications",
        ["job_embedding"],
        postgresql_using="hnsw",
        postgresql_ops={"job_embedding": "vector_cosine_ops"},
    )


def downgrade() -> None:
    op.drop_index("applications_job_embedding_hnsw", table_name="applications")
