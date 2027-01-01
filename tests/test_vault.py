import json
import sqlite3
from dataclasses import replace

import pytest

from queryvault.catalog import CATALOG
from queryvault.cli import main
from queryvault.model import Query
from queryvault.store import Vault, default_path


def personal(title="My query"):
    return Query.custom(title, "sqlite", "Practice", "A saved SQL example", "DROP TABLE custom_queries;")


def test_catalog():
    assert len(CATALOG) == 41
    assert len({q.id for q in CATALOG}) == len(CATALOG)
    assert {q.dialect for q in CATALOG} == {"general", "sqlite", "postgresql"}
    for q in CATALOG:
        q.validate()
        assert q.builtin


def test_vault_persistence(tmp_path):
    path = tmp_path / "vault.db"
    q = personal()
    with Vault(path) as vault:
        assert vault.search("inner join", "general")[0].id == "inner-join"
        assert all(q.dialect == "sqlite" for q in vault.search(dialect="sqlite"))
        assert vault.search("no-such-query") == []
        vault.save(q)
        assert vault.search("drop table", custom_only=True) == [q]
        assert vault.search(category="practice") == [q]
        assert vault.toggle_favorite(q.id)
        assert vault.toggle_favorite("inner-join")
        assert set(vault.search(favorites_only=True)) == {q, vault.get("inner-join")}
        vault.save(replace(q, title="Updated"), replace=True)
        with pytest.raises(ValueError):
            vault.delete("inner-join")
        with pytest.raises(ValueError):
            vault.save(vault.get("inner-join"), replace=True)
    assert path.stat().st_mode & 0o777 == 0o600
    with Vault(path) as vault:
        assert vault.get(q.id).title == "Updated"
        assert vault.favorites() == {q.id, "inner-join"}
        vault.delete(q.id)
        assert vault.custom_queries() == ()
        assert vault.favorites() == {"inner-join"}


def test_external_database_not_modified(tmp_path):
    path = tmp_path / "external.db"
    with sqlite3.connect(path) as db:
        db.execute("CREATE TABLE customers (id INTEGER)")
    before = path.read_bytes()
    with pytest.raises(ValueError, match="refusing"):
        Vault(path)
    assert path.read_bytes() == before


def test_backup_round_trip_and_conflict(tmp_path):
    backup = tmp_path / "backup.json"
    q = replace(personal(), tags="work, practice")
    with Vault(tmp_path / "one.db") as vault:
        vault.save(q)
        vault.toggle_favorite(q.id)
        vault.toggle_favorite("inner-join")
        vault.export_backup(backup)
        with pytest.raises(FileExistsError):
            vault.export_backup(backup)
    with Vault(tmp_path / "two.db") as vault:
        assert vault.import_backup(backup) == 1
        assert vault.get(q.id) == q
        assert vault.favorites() == {q.id, "inner-join"}
        assert vault.import_backup(backup) == 0
        vault.save(replace(q, title="Local edit"), replace=True)
        with pytest.raises(ValueError, match="Conflicting"):
            vault.import_backup(backup)
        assert vault.get(q.id).title == "Local edit"


def test_invalid_backup_is_atomic(tmp_path):
    from dataclasses import asdict

    path = tmp_path / "invalid.json"
    q = personal()
    payload = {"format": "queryvault", "version": 2, "queries": [asdict(q)],
               "favorites": ["unknown"]}
    path.write_text(json.dumps(payload))
    with Vault(tmp_path / "vault.db") as vault:
        with pytest.raises(ValueError, match="unknown favorite"):
            vault.import_backup(path)
        assert vault.custom_queries() == ()
        assert vault.favorites() == set()
        payload["favorites"] = []
        payload["queries"].append(asdict(q))
        path.write_text(json.dumps(payload))
        with pytest.raises(ValueError, match="duplicate"):
            vault.import_backup(path)
        assert vault.custom_queries() == ()
        path.write_text("{not JSON")
        with pytest.raises(ValueError, match="Invalid JSON"):
            vault.import_backup(path)


def test_cli(tmp_path, capsys, monkeypatch):
    monkeypatch.setenv("XDG_DATA_HOME", str(tmp_path))
    assert default_path() == tmp_path / "queryvault" / "vault.db"
    assert main(["list", "--dialect", "sqlite", "--json"]) == 0
    items = json.loads(capsys.readouterr().out)
    assert items and all(q["dialect"] == "sqlite" for q in items)
    sql = tmp_path / "input.sql"
    sql.write_text("SELECT 123;")
    assert main(["add", "--title", "Test", "--tags", "practice, sql", "--file", str(sql)]) == 0
    id = capsys.readouterr().out.strip()
    assert main(["show", id, "--sql"]) == 0
    assert capsys.readouterr().out.strip() == "SELECT 123;"
    out = tmp_path / "out.sql"
    assert main(["export-sql", id, str(out)]) == 0
    assert out.read_text() == "SELECT 123;\n"
    assert main(["export-sql", id, str(out)]) == 2
    assert main(["favorite", id]) == 0
    backup = tmp_path / "backup.json"
    assert main(["export", str(backup)]) == 0
    assert main(["--db", str(tmp_path / "other.db"), "import", str(backup)]) == 0
    with Vault(tmp_path / "other.db") as vault:
        assert vault.get(id).sql == "SELECT 123;"
        assert vault.favorites() == {id}
        assert vault.get(id).tag_list == ("practice", "sql")
        assert vault.usage() == {}


def test_validation():
    with pytest.raises(ValueError):
        Query.custom("", "general", "Practice", "", "SELECT 1;")
    with pytest.raises(ValueError):
        Query.custom("test", "general", "All", "", "SELECT 1;")
    with pytest.raises(ValueError):
        Query.custom("test", "general", "Practice", "", "")


def test_upgrade_v1_database_and_legacy_backup(tmp_path):
    from dataclasses import asdict

    from queryvault.store import APP_ID

    q = personal()
    path = tmp_path / "legacy.db"
    with sqlite3.connect(path) as db:
        db.executescript(f"""
            PRAGMA application_id={APP_ID};
            PRAGMA user_version=1;
            CREATE TABLE custom_queries (id TEXT PRIMARY KEY, title TEXT NOT NULL,
                dialect TEXT NOT NULL, category TEXT NOT NULL, description TEXT NOT NULL,
                sql TEXT NOT NULL);
            CREATE TABLE favorites (id TEXT PRIMARY KEY);
        """)
        db.execute("INSERT INTO custom_queries VALUES (?,?,?,?,?,?)",
                   (q.id, q.title, q.dialect, q.category, q.description, q.sql))
        db.execute("INSERT INTO favorites VALUES (?)", (q.id,))
    with Vault(path) as vault:
        assert vault.get(q.id) == q
        assert vault.favorites() == {q.id}
        assert vault.db.execute("PRAGMA user_version").fetchone()[0] == 2
        vault.record_use(q.id)
        assert vault.usage()[q.id][0] == 1
    with Vault(path) as vault:
        assert vault.usage()[q.id][0] == 1
    legacy = asdict(q)
    legacy.pop("tags")
    backup = tmp_path / "legacy.json"
    backup.write_text(json.dumps({"format": "queryvault", "version": 1,
                                  "queries": [legacy], "favorites": [q.id]}))
    with Vault(tmp_path / "restored.db") as vault:
        assert vault.import_backup(backup) == 1
        assert vault.get(q.id) == q
        assert vault.favorites() == {q.id}


def test_tags_usage_and_sorting(tmp_path):
    q = replace(personal(), tags="work, SQL")
    with Vault(tmp_path / "vault.db") as vault:
        vault.save(q)
        assert vault.search(tag="sql") == [q]
        assert vault.search("work", custom_only=True) == [q]
        assert vault.search(builtin_only=True) == list(CATALOG)
        assert vault.search(recent_only=True) == []
        vault.record_use("inner-join")
        vault.record_use(q.id)
        out = tmp_path / "export.sql"
        vault.export_sql(q.id, out)
        with pytest.raises(FileExistsError):
            vault.export_sql(q.id, out)
        assert vault.usage()[q.id][0] == 2
        assert [item.id for item in vault.search(recent_only=True, sort="recent")] == [
            q.id, "inner-join"]
        assert vault.search(sort="frequent")[0] == q
        vault.delete(q.id)
        assert q.id not in vault.usage()
