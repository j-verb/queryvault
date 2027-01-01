"""Interactive library and scriptable query management."""

import argparse
import json
import sqlite3
import sys
from dataclasses import asdict
from pathlib import Path

from . import __version__
from .model import DIALECTS, MAX_SQL, Query
from .store import Vault, default_path


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Local SQL reference library (never executes SQL)")
    parser.add_argument("--version", action="version", version=f"QueryVault {__version__}")
    parser.add_argument("--db", type=Path, default=default_path(), help="Local vault database")
    commands = parser.add_subparsers(dest="command")
    list_cmd = commands.add_parser("list", help="Search and list snippets")
    list_cmd.add_argument("--search", default="")
    list_cmd.add_argument("--dialect", choices=("all", *DIALECTS), default="all")
    list_cmd.add_argument("--category", default="all")
    list_cmd.add_argument("--favorites", action="store_true")
    list_cmd.add_argument("--custom", action="store_true")
    list_cmd.add_argument("--reference", action="store_true")
    list_cmd.add_argument("--tag", default="")
    list_cmd.add_argument("--recent", action="store_true")
    list_cmd.add_argument("--sort", choices=("default", "title", "recent", "frequent"),
                          default="default")
    list_cmd.add_argument("--json", action="store_true")
    show = commands.add_parser("show", help="Print a snippet by ID")
    show.add_argument("id")
    show.add_argument("--sql", action="store_true", help="Print only the SQL")
    add = commands.add_parser("add", help="Save a SQL file as a personal snippet")
    add.add_argument("--title", required=True)
    add.add_argument("--dialect", choices=DIALECTS, default="general")
    add.add_argument("--category", default="Personal")
    add.add_argument("--description", default="")
    add.add_argument("--tags", default="", help="Comma-separated tags")
    add.add_argument("--file", type=Path, required=True)
    favorite = commands.add_parser("favorite", help="Toggle a favorite")
    favorite.add_argument("id")
    export = commands.add_parser("export", help="Export personal snippets and favorites as JSON")
    export.add_argument("path", type=Path)
    imp = commands.add_parser("import", help="Import a QueryVault JSON backup")
    imp.add_argument("path", type=Path)
    sql_export = commands.add_parser("export-sql", help="Save a single query to a new SQL file")
    sql_export.add_argument("id")
    sql_export.add_argument("path", type=Path)
    args = parser.parse_args(argv)
    try:
        with Vault(args.db) as vault:
            if not args.command:
                from .tui import QueryVaultApp

                QueryVaultApp(vault).run()
            elif args.command == "list":
                queries = vault.search(
                    args.search, args.dialect, args.category, args.favorites, args.custom,
                    builtin_only=args.reference, tag=args.tag, recent_only=args.recent,
                    sort="recent" if args.recent and args.sort == "default" else args.sort
                )
                favs = vault.favorites()
                usage = vault.usage()
                if args.json:
                    print(
                        json.dumps(
                            [dict(asdict(q), favorite=q.id in favs, uses=usage.get(q.id, (0, ""))[0],
                                  last_used=usage.get(q.id, (0, ""))[1]) for q in queries],
                            ensure_ascii=False,
                            indent=2,
                        )
                    )
                else:
                    for q in queries:
                        print(
                            f"{'*' if q.id in favs else ' '} {q.id:<27} {q.dialect:<11} {q.title}"
                        )
            elif args.command == "show":
                q = vault.get(args.id)
                if args.sql:
                    print(q.sql)
                else:
                    print(f"{q.title} · {q.dialect} · {q.category}\n{q.description}\n\n{q.sql}")
            elif args.command == "add":
                with args.file.open(encoding="utf-8") as handle:
                    sql = handle.read(MAX_SQL + 1)
                if len(sql) > MAX_SQL:
                    raise ValueError("SQL file exceeds 100,000 characters")
                query = Query.custom(args.title, args.dialect, args.category, args.description, sql, args.tags)
                vault.save(query)
                print(query.id)
            elif args.command == "favorite":
                print("Added favorite" if vault.toggle_favorite(args.id) else "Removed favorite")
            elif args.command == "export":
                vault.export_backup(args.path)
                print(f"Saved {args.path}")
            elif args.command == "import":
                count = vault.import_backup(args.path)
                print(f"Imported {count} new personal snippets; favorites restored")
            elif args.command == "export-sql":
                vault.export_sql(args.id, args.path)
                print(f"Saved {args.path}")
    except (OSError, ValueError, sqlite3.Error) as exc:
        print(f"queryvault: {exc}", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
