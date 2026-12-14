"""/readyz compares the DB revision with HEAD_REVISION: it must name the newest migration."""

from pathlib import Path

from app.api.routes.health import HEAD_REVISION

MIGRATIONS = Path(__file__).resolve().parents[2] / "migrations"


def test_head_revision_is_the_newest_migration():
    versions = sorted(p.name[:4] for p in (MIGRATIONS / "versions").glob("[0-9][0-9][0-9][0-9]_*.py"))
    assert HEAD_REVISION == versions[-1]


def test_every_version_has_its_sql():
    versions = {p.name[:4] for p in (MIGRATIONS / "versions").glob("[0-9][0-9][0-9][0-9]_*.py")}
    sql = {p.name[:4] for p in (MIGRATIONS / "sql").glob("[0-9][0-9][0-9][0-9]_*.sql")}
    assert versions == sql
