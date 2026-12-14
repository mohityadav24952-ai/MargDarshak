"""D-015 heritage_sites (ASI monuments + Wikimedia Commons attribution).

Revision ID: 0002
"""

from pathlib import Path

from alembic import op

revision = "0002"
down_revision = "0001"
branch_labels = None
depends_on = None

SQL = Path(__file__).resolve().parents[1] / "sql" / "0002_heritage_sites.sql"


def _exec_script(sql: str) -> None:
    # Raw DB-API cursor, no parameters: psycopg then sends the text unchanged. exec_driver_sql passes an
    # empty parameter set, which makes psycopg parse %I inside format() as a placeholder (D-020).
    cur = op.get_bind().connection.cursor()
    try:
        cur.execute(sql)
    finally:
        cur.close()


def upgrade() -> None:
    _exec_script(SQL.read_text(encoding="utf-8"))


def downgrade() -> None:
    op.execute("DROP TABLE IF EXISTS heritage_sites")
