"""initial schema with row-level security

Revision ID: 0001
Revises:
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from pgvector.sqlalchemy import Vector
from sqlalchemy.dialects import postgresql

revision: str = "0001"
down_revision: str | None = None
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

TENANT_TABLES = ("companies", "cv_versions", "applications", "stage_events")

# Written out in full rather than formatted from the table list, so every statement
# that runs is visible in review and SAST sees no string-built SQL.
#
# A setting never made reads as NULL, but once a pooled connection has run a
# transaction-local set_config it reads as '' afterwards. NULLIF maps both to NULL,
# which equals no user_id, so a forgotten tenant sees nothing rather than failing on
# an invalid uuid cast.
ACCESS_STATEMENTS = (
    "GRANT SELECT, INSERT, UPDATE, DELETE ON companies TO hiretrack_app",
    "ALTER TABLE companies ENABLE ROW LEVEL SECURITY",
    "CREATE POLICY companies_owner ON companies TO hiretrack_app "
    "USING (user_id = NULLIF(current_setting('app.user_id', true), '')::uuid) "
    "WITH CHECK (user_id = NULLIF(current_setting('app.user_id', true), '')::uuid)",
    "GRANT SELECT, INSERT, UPDATE, DELETE ON cv_versions TO hiretrack_app",
    "ALTER TABLE cv_versions ENABLE ROW LEVEL SECURITY",
    "CREATE POLICY cv_versions_owner ON cv_versions TO hiretrack_app "
    "USING (user_id = NULLIF(current_setting('app.user_id', true), '')::uuid) "
    "WITH CHECK (user_id = NULLIF(current_setting('app.user_id', true), '')::uuid)",
    "GRANT SELECT, INSERT, UPDATE, DELETE ON applications TO hiretrack_app",
    "ALTER TABLE applications ENABLE ROW LEVEL SECURITY",
    "CREATE POLICY applications_owner ON applications TO hiretrack_app "
    "USING (user_id = NULLIF(current_setting('app.user_id', true), '')::uuid) "
    "WITH CHECK (user_id = NULLIF(current_setting('app.user_id', true), '')::uuid)",
    "GRANT SELECT, INSERT, UPDATE, DELETE ON stage_events TO hiretrack_app",
    "ALTER TABLE stage_events ENABLE ROW LEVEL SECURITY",
    "CREATE POLICY stage_events_owner ON stage_events TO hiretrack_app "
    "USING (user_id = NULLIF(current_setting('app.user_id', true), '')::uuid) "
    "WITH CHECK (user_id = NULLIF(current_setting('app.user_id', true), '')::uuid)",
)


def _id() -> sa.Column[sa.Uuid]:
    return sa.Column("id", sa.UUID(), server_default=sa.text("gen_random_uuid()"), primary_key=True)


def _owner() -> sa.Column[sa.Uuid]:
    return sa.Column(
        "user_id", sa.UUID(), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False
    )


def _created_at() -> sa.Column[sa.DateTime]:
    return sa.Column(
        "created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False
    )


def upgrade() -> None:
    op.execute("CREATE EXTENSION IF NOT EXISTS vector")
    op.execute(
        "DO $$ BEGIN IF NOT EXISTS (SELECT FROM pg_roles WHERE rolname = 'hiretrack_app') "
        "THEN CREATE ROLE hiretrack_app NOLOGIN; END IF; END $$"
    )

    op.create_table(
        "users",
        _id(),
        sa.Column("email", sa.String(320), nullable=False, unique=True),
        _created_at(),
    )
    op.create_table(
        "companies",
        _id(),
        _owner(),
        sa.Column("name", sa.String(200), nullable=False),
        sa.Column(
            "size",
            sa.Enum("startup", "small", "medium", "large", name="company_size"),
            nullable=False,
        ),
        _created_at(),
        sa.UniqueConstraint("id", "user_id"),
    )
    op.create_index(
        "companies_user_name_key",
        "companies",
        ["user_id", sa.literal_column("lower(name)")],
        unique=True,
    )
    op.create_table(
        "cv_versions",
        _id(),
        _owner(),
        sa.Column("label", sa.String(80), nullable=False),
        sa.Column("body", sa.Text(), nullable=False),
        _created_at(),
        sa.UniqueConstraint("id", "user_id"),
        sa.UniqueConstraint("user_id", "label"),
    )
    op.create_table(
        "applications",
        _id(),
        _owner(),
        sa.Column("company_id", sa.UUID(), nullable=False),
        sa.Column("cv_version_id", sa.UUID(), nullable=True),
        sa.Column("role_title", sa.String(200), nullable=False),
        sa.Column("applied_on", sa.Date(), nullable=False),
        sa.Column("source", sa.String(120), nullable=True),
        sa.Column("job_post", postgresql.JSONB(), nullable=True),
        sa.Column("job_embedding", Vector(768), nullable=True),
        _created_at(),
        sa.UniqueConstraint("id", "user_id"),
        sa.ForeignKeyConstraint(
            ["company_id", "user_id"], ["companies.id", "companies.user_id"], ondelete="CASCADE"
        ),
        sa.ForeignKeyConstraint(
            ["cv_version_id", "user_id"], ["cv_versions.id", "cv_versions.user_id"]
        ),
    )
    op.create_index("applications_user_applied_idx", "applications", ["user_id", "applied_on"])
    op.create_table(
        "stage_events",
        _id(),
        _owner(),
        sa.Column("application_id", sa.UUID(), nullable=False),
        sa.Column(
            "stage",
            sa.Enum(
                "applied",
                "screening",
                "interview",
                "offer",
                "rejected",
                "withdrawn",
                name="stage",
            ),
            nullable=False,
        ),
        sa.Column("occurred_on", sa.Date(), nullable=False),
        sa.Column("note", sa.Text(), nullable=True),
        _created_at(),
        sa.ForeignKeyConstraint(
            ["application_id", "user_id"],
            ["applications.id", "applications.user_id"],
            ondelete="CASCADE",
        ),
    )
    op.create_index(
        "stage_events_application_idx", "stage_events", ["application_id", "occurred_on"]
    )

    # The API role can read and write rows but not change the schema. users holds
    # only id and email and is looked up by the verified token's email, so it has
    # no policy; every other table is filtered to the user set for the transaction.
    op.execute("GRANT USAGE ON SCHEMA public TO hiretrack_app")
    op.execute("GRANT SELECT, INSERT ON users TO hiretrack_app")
    for statement in ACCESS_STATEMENTS:
        op.execute(statement)


def downgrade() -> None:
    for table in reversed(TENANT_TABLES):
        op.drop_table(table)
    op.drop_table("users")
    op.execute("DROP TYPE stage")
    op.execute("DROP TYPE company_size")
    op.execute("REVOKE USAGE ON SCHEMA public FROM hiretrack_app")
