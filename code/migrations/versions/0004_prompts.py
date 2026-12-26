"""Prompts: a local registry of named prompts with immutable, numbered versions.

Revision ID: 0004
Revises: 0003
Create Date: 2027-02-01

Prompt snapshots of runs live inside the existing run snapshot JSON, so runs
need no new column.
"""

from collections.abc import Sequence

from alembic import op

revision: str = "0004"
down_revision: str | None = "0003"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

_SCHEMA = "avh_evalscore_v1"
_UPGRADE = (
    f"""
    CREATE TABLE {_SCHEMA}.prompts (
        id             uuid            NOT NULL,
        name           varchar(255)    NOT NULL,
        description    text            NULL,
        latest_version integer         NOT NULL,
        created_at     timestamptz(6)  NOT NULL,
        updated_at     timestamptz(6)  NOT NULL,
        CONSTRAINT prompts_pkey PRIMARY KEY (id),
        CONSTRAINT uq_prompts_name UNIQUE (name),
        CONSTRAINT ck_prompts_latest_version CHECK (latest_version >= 1)
    )
    """,
    f"""
    CREATE TABLE {_SCHEMA}.prompt_versions (
        prompt_id      uuid            NOT NULL,
        version        integer         NOT NULL,
        messages       jsonb           NOT NULL,
        origin         varchar(32)     NOT NULL,
        notes          text            NULL,
        author         varchar(255)    NULL,
        content_sha256 varchar(64)     NOT NULL,
        created_at     timestamptz(6)  NOT NULL,
        CONSTRAINT prompt_versions_pkey PRIMARY KEY (prompt_id, version),
        CONSTRAINT prompt_versions_prompt_id_fkey
            FOREIGN KEY (prompt_id)
            REFERENCES {_SCHEMA}.prompts (id)
            ON DELETE CASCADE,
        CONSTRAINT ck_prompt_versions_version CHECK (version >= 1),
        CONSTRAINT ck_prompt_versions_origin
            CHECK (origin IN ('MANUAL', 'OPTIMIZER', 'IMPORTED'))
    )
    """,
)


def upgrade() -> None:
    for statement in _UPGRADE:
        op.execute(statement)


def downgrade() -> None:
    op.drop_table("prompt_versions", schema=_SCHEMA)
    op.drop_table("prompts", schema=_SCHEMA)
