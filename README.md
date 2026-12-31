# QueryVault

A keyboard-first SQL reference and personal snippet library for the terminal.
Part of the same workflow as Codelex, SchemaLens and DBDiff.

**Version 0.1.0** · Python 3.10+ · Linux terminal / tmux

QueryVault is a reference and learning tool, not a database client. SQL is
stored and displayed as text; QueryVault never connects to your application
database or executes your snippets.

## Installation

From the project root (the directory containing `pyproject.toml`):

```sh
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -e '.[dev]'
queryvault --version
queryvault
```

Use the existing virtual environment instead if you already have one.

## Getting started

The left panel lists matching queries. The right panel explains the selected
query and displays syntax-highlighted SQL. There are 41 original examples
covering basic SELECTs, joins, aggregates, CTEs, window functions, data quality,
schema inspection, indexes, transactions and administration.

- Search for `join`, `duplicates` or `index`.
- Choose All SQL, General, SQLite or PostgreSQL.
- Filter by category, favorites or personal queries.
- Save a favorite, or create and edit your own personal snippets.
- Export an individual SQL file or back up your personal library.

Examples use hypothetical table names; adapt them to a disposable practice
database. General SQL examples are intended for SQLite and PostgreSQL where
applicable, not every SQL engine. Review write operations (including transaction
examples) before executing them in a separate client.

| Key | Action |
| --- | --- |
| Up / Down or j / k | Browse results |
| / | Search |
| Enter / Esc | Return to results from search |
| [ / ] | Previous / next dialect |
| Tab / Shift+Tab | Move between controls and preview |
| f | Toggle favorite |
| a | Add personal query |
| e | Edit personal query |
| d | Delete personal query (confirmation required) |
| Ctrl+S | Save editor |
| s | Export selected SQL to a new file |
| x | Export personal backup |
| i | Import personal backup |
| q | Quit |

Built-in examples are read-only. To customize an example, create a personal
snippet using its SQL.

## Command line

```sh
queryvault list --search join
queryvault list --dialect postgresql --category Schema
queryvault list --favorites
queryvault list --custom --json
queryvault show inner-join
queryvault show inner-join --sql
queryvault favorite inner-join
queryvault export-sql inner-join join-example.sql
queryvault add --title 'My practice query' --dialect sqlite --file join-example.sql
queryvault export queryvault-backup.json
queryvault import queryvault-backup.json
```

Use `queryvault --help` or `queryvault list --help` for more options.
A separate vault can be selected with `queryvault --db /path/to/new-vault.db`
before the command or when opening the interface.

## Local storage and exports

The local library is stored in `$XDG_DATA_HOME/queryvault/vault.db` (default:
`~/.local/share/queryvault/vault.db`). QueryVault refuses to use existing
unrelated database files. Newly created vault and export files have owner-only
permissions on Linux. They are not encrypted: avoid saving passwords or other
secrets in snippets.

JSON backups contain personal snippets and favorite IDs, not the built-in
catalog. Import merges identical records and favorites, rejects conflicts
without partial changes, and supports backups up to 5 MB. Exports refuse to
overwrite existing files. SQL export saves only the selected query text.

## Development

```sh
python -m pip install -e '.[dev]'
python -m pytest -q
python -m ruff check .
```

Tests cover catalog validation, local persistence, favorites, import/export,
CLI commands, and a headless terminal interaction.

## License

MIT.
