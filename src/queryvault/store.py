"""Private, local SQLite storage. Stored query text is never executed."""

import json
import os
import sqlite3
from dataclasses import asdict
from datetime import datetime, timezone
from pathlib import Path

from typing_extensions import Self

from .catalog import CATALOG
from .model import Query

APP_ID = 0x51565431
BUILTINS = {q.id: q for q in CATALOG}
MAX_BACKUP = 5_000_000


def default_path() -> Path:
    root = Path(os.environ.get("XDG_DATA_HOME") or Path.home() / ".local" / "share")
    return root / "queryvault" / "vault.db"


def write_new(path: str | Path, content: str) -> None:
    """Refuse overwriting, including existing SQLite databases."""
    fd = os.open(Path(path).expanduser(), os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    with os.fdopen(fd, "w", encoding="utf-8") as handle:
        handle.write(content)


class Vault:
    def __init__(self, path: str | Path):
        self.path = Path(path).expanduser()
        self.path.parent.mkdir(parents=True, mode=0o700, exist_ok=True)
        fresh = False
        try:
            fd = os.open(self.path, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600)
            os.close(fd)
            fresh = True
        except FileExistsError:
            pass
        self.db = sqlite3.connect(self.path, timeout=5)
        self.db.row_factory = sqlite3.Row
        try:
            self.db.execute("PRAGMA trusted_schema=OFF")
            if fresh:
                self.db.executescript(f"""
                    BEGIN IMMEDIATE;
                    PRAGMA application_id={APP_ID};
                    PRAGMA user_version=2;
                    CREATE TABLE custom_queries (
                        id TEXT PRIMARY KEY, title TEXT NOT NULL, dialect TEXT NOT NULL,
                        category TEXT NOT NULL, description TEXT NOT NULL, sql TEXT NOT NULL,
                        tags TEXT NOT NULL DEFAULT ''
                    );
                    CREATE TABLE favorites (id TEXT PRIMARY KEY);
                    CREATE TABLE usage (id TEXT PRIMARY KEY, count INTEGER NOT NULL,
                                        last_used TEXT NOT NULL);
                    COMMIT;
                """)
            else:
                # Lock before inspecting the version so simultaneous upgrades serialize.
                with self.db:
                    self.db.execute("BEGIN IMMEDIATE")
                    application = self.db.execute("PRAGMA application_id").fetchone()[0]
                    version = self.db.execute("PRAGMA user_version").fetchone()[0]
                    if application != APP_ID or version not in (1, 2):
                        raise ValueError("Not a supported QueryVault database; refusing to modify it")
                    if version == 1:
                        self.db.execute("ALTER TABLE custom_queries ADD COLUMN tags "
                                        "TEXT NOT NULL DEFAULT ''")
                        self.db.execute("CREATE TABLE usage (id TEXT PRIMARY KEY, "
                                        "count INTEGER NOT NULL, last_used TEXT NOT NULL)")
                        self.db.execute("PRAGMA user_version=2")
        except Exception:
            self.db.close()
            raise

    def __enter__(self) -> Self:
        return self

    def __exit__(self, *args) -> None:
        self.close()

    def close(self) -> None:
        self.db.close()

    def custom_queries(self) -> tuple[Query, ...]:
        return tuple(
            Query(**dict(row))
            for row in self.db.execute(
                "SELECT id,title,dialect,category,description,sql,tags FROM custom_queries ORDER BY id"
            )
        )

    def all(self) -> tuple[Query, ...]:
        return (*CATALOG, *self.custom_queries())

    def get(self, query_id: str) -> Query:
        if query_id in BUILTINS:
            return BUILTINS[query_id]
        row = self.db.execute(
            "SELECT id,title,dialect,category,description,sql,tags FROM custom_queries WHERE id=?",
            (query_id,),
        ).fetchone()
        if row is None:
            raise ValueError(f"Unknown query ID: {query_id}")
        return Query(**dict(row))

    def favorites(self) -> set[str]:
        return {row["id"] for row in self.db.execute("SELECT id FROM favorites")}

    def toggle_favorite(self, query_id: str) -> bool:
        self.get(query_id)
        with self.db:
            if self.db.execute("DELETE FROM favorites WHERE id=?", (query_id,)).rowcount:
                return False
            self.db.execute("INSERT INTO favorites (id) VALUES (?)", (query_id,))
            return True

    def save(self, query: Query, *, replace: bool = False) -> None:
        query.validate()
        if query.builtin or not query.id.startswith("user-") or query.id in BUILTINS:
            raise ValueError("Built-in queries cannot be edited")
        values = (
            query.id,
            query.title,
            query.dialect,
            query.category,
            query.description,
            query.sql,
            query.tags,
        )
        with self.db:
            if replace:
                changed = self.db.execute(
                    "UPDATE custom_queries SET title=?,dialect=?,category=?,description=?,sql=?,tags=? "
                    "WHERE id=?",
                    (*values[1:], values[0]),
                ).rowcount
                if not changed:
                    raise ValueError("Custom query no longer exists")
            else:
                self.db.execute(
                    "INSERT INTO custom_queries (id,title,dialect,category,description,sql,tags) "
                    "VALUES (?,?,?,?,?,?,?)",
                    values,
                )

    def delete(self, query_id: str) -> None:
        if self.get(query_id).builtin:
            raise ValueError("Built-in queries cannot be deleted")
        with self.db:
            self.db.execute("DELETE FROM custom_queries WHERE id=?", (query_id,))
            self.db.execute("DELETE FROM favorites WHERE id=?", (query_id,))
            self.db.execute("DELETE FROM usage WHERE id=?", (query_id,))

    def usage(self) -> dict[str, tuple[int, str]]:
        return {r["id"]: (r["count"], r["last_used"])
                for r in self.db.execute("SELECT id,count,last_used FROM usage")}

    def record_use(self, query_id: str) -> None:
        self.get(query_id)
        now = datetime.now(timezone.utc).isoformat()
        with self.db:
            self.db.execute(
                "INSERT INTO usage (id,count,last_used) VALUES (?,1,?) "
                "ON CONFLICT(id) DO UPDATE SET count=count+1,last_used=excluded.last_used",
                (query_id, now),
            )

    def export_sql(self, query_id: str, path: str | Path) -> None:
        write_new(path, self.get(query_id).sql + "\n")
        self.record_use(query_id)

    def search(
        self,
        text: str = "",
        dialect: str = "all",
        category: str = "all",
        favorites_only: bool = False,
        custom_only: bool = False,
        *,
        builtin_only: bool = False,
        tag: str = "",
        recent_only: bool = False,
        sort: str = "default",
    ) -> list[Query]:
        terms = text.casefold().split()
        favorites = self.favorites() if favorites_only else set()
        usage = self.usage()
        results = [
            q
            for q in self.all()
            if (dialect == "all" or q.dialect == dialect)
            and (category == "all" or q.category.casefold() == category.casefold())
            and (not favorites_only or q.id in favorites)
            and (not custom_only or not q.builtin)
            and (not builtin_only or q.builtin)
            and (not recent_only or q.id in usage)
            and (not tag or tag.casefold() in {t.casefold() for t in q.tag_list})
            and all(
                t in f"{q.id} {q.title} {q.dialect} {q.category} {q.description} {q.sql} {q.tags}".casefold()
                for t in terms
            )
        ]
        if sort == "recent":
            results.sort(key=lambda q: usage.get(q.id, (0, ""))[1], reverse=True)
        elif sort == "frequent":
            results.sort(key=lambda q: usage.get(q.id, (0, "")), reverse=True)
        elif sort == "title":
            results.sort(key=lambda q: q.title.casefold())
        return results

    def export_backup(self, path: str | Path) -> None:
        payload = {
            "format": "queryvault",
            "version": 2,
            "queries": [asdict(q) for q in self.custom_queries()],
            "favorites": sorted(self.favorites()),
        }
        content = json.dumps(payload, ensure_ascii=False, indent=2) + "\n"
        if len(content.encode("utf-8")) > MAX_BACKUP:
            raise ValueError("Backup is larger than 5 MB")
        write_new(path, content)

    def import_backup(self, path: str | Path) -> int:
        with Path(path).expanduser().open("rb") as handle:
            raw = handle.read(MAX_BACKUP + 1)
        if len(raw) > MAX_BACKUP:
            raise ValueError("Backup is larger than 5 MB")
        try:
            payload = json.loads(raw)
        except (ValueError, UnicodeError) as exc:
            raise ValueError("Invalid JSON backup") from exc
        if (
            not isinstance(payload, dict)
            or payload.get("format") != "queryvault"
            or type(payload.get("version")) is not int
            or payload["version"] not in (1, 2)
            or not isinstance(payload.get("queries"), list)
            or not isinstance(payload.get("favorites"), list)
        ):
            raise ValueError("Unsupported QueryVault backup format")
        incoming: dict[str, Query] = {}
        fields = {"id", "title", "dialect", "category", "description", "sql", "builtin"}
        if payload["version"] == 2:
            fields.add("tags")
        for item in payload["queries"]:
            if (
                not isinstance(item, dict)
                or set(item) != fields
                or item["builtin"] is not False
                or any(not isinstance(item[k], str) for k in item if k != "builtin")
            ):
                raise ValueError("Invalid custom query in backup")
            q = Query(**item)
            q.validate()
            if not q.id.startswith("user-") or q.id in incoming or q.id in BUILTINS:
                raise ValueError("Invalid or duplicate custom query ID")
            incoming[q.id] = q
        favs = payload["favorites"]
        if any(not isinstance(id, str) for id in favs):
            raise ValueError("Invalid favorite in backup")
        # All validation and conflict checks precede writes, then transaction is atomic.
        with self.db:
            self.db.execute("BEGIN IMMEDIATE")
            existing = {q.id: q for q in self.custom_queries()}
            if set(favs) - (BUILTINS.keys() | existing.keys() | incoming.keys()):
                raise ValueError("Backup references an unknown favorite")
            for query_id, query in incoming.items():
                if query_id in existing and existing[query_id] != query:
                    raise ValueError(f"Conflicting custom query ID: {query_id}; nothing imported")
            new = [q for q in incoming.values() if q.id not in existing]
            self.db.executemany(
                "INSERT INTO custom_queries (id,title,dialect,category,description,sql,tags) "
                "VALUES (?,?,?,?,?,?,?)",
                [(q.id, q.title, q.dialect, q.category, q.description, q.sql, q.tags) for q in new],
            )
            self.db.executemany(
                "INSERT OR IGNORE INTO favorites (id) VALUES (?)", [(id,) for id in favs]
            )
        return len(new)
