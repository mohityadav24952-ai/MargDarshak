"""§7.2 DDL (first migration) + D-001 Supabase amendments.

Revision ID: 0001
"""

from pathlib import Path

from alembic import op

revision = "0001"
down_revision = None
branch_labels = None
depends_on = None

SQL = Path(__file__).resolve().parents[1] / "sql" / "0001_initial.sql"


def _exec_script(sql: str) -> None:
    # Raw DB-API cursor, no parameters: psycopg then sends the text unchanged. exec_driver_sql passes an
    # empty parameter set, which makes psycopg parse %I inside format() as a placeholder (D-020).
    cur = op.get_bind().connection.cursor()
    try:
        cur.execute(sql)
    finally:
        cur.close()


def upgrade() -> None:
    op.execute("CREATE EXTENSION IF NOT EXISTS pg_trgm")
    op.execute("CREATE EXTENSION IF NOT EXISTS vector")
    _exec_script(SQL.read_text(encoding="utf-8"))


def downgrade() -> None:
    raise NotImplementedError("0001 is the baseline; restore from backup instead.")
