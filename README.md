# QueryVault

A keyboard-first SQL reference and personal snippet library for the terminal.
Part of the same workflow as Codelex, SchemaLens and DBDiff.

**Version 0.2.1** · Python 3.10+ · Linux terminal / tmux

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

My Vault is the default tab, showing your own saved queries. The left panel
lists matching queries and usage counts; the right panel explains the selected
query and displays syntax-highlighted SQL, tags, and recent usage.

- **My Vault:** your own queries, stored locally.
- **Favorites:** starred personal and reference queries.
- **Recent:** queries you have requested to copy or successfully exported.
- **SQL Reference:** 41 original built-in SQL examples.

The reference library contains examples
covering basic SELECTs, joins, aggregates, CTEs, window functions, data quality,
schema inspection, indexes, transactions and administration.

- Search for `join`, `duplicates` or `index`.
- Choose All dialects, General, SQLite or PostgreSQL from the filter.
- Filter by category or tag and sort by title, recent usage or most used.
- Add your own snippet with `a`; enter comma-separated project tags if desired.
- Import an existing UTF-8 SQL file with `m` and review it in the editor.
- Duplicate a reference query with `b` and customize it in your own vault.
- Copy SQL with `c`, export individual SQL with `s`, or back up your library.

Examples use hypothetical table names; adapt them to a disposable practice
database. General SQL examples are intended for SQLite and PostgreSQL where
applicable, not every SQL engine. Review write operations (including transaction
examples) before executing them in a separate client.

| Key | Action |
| --- | --- |
| Up / Down or j / k | Browse results |
| / | Search |
| Enter / Esc | Return to results from search |
| [ / ] | Previous / next tab |
| Tab / Shift+Tab | Move between controls and preview |
| f | Toggle favorite |
| a | Add personal query |
| e | Edit personal query |
| d | Delete personal query (confirmation required) |
| Ctrl+S | Save editor |
| c | Request clipboard copy (OSC 52) |
| b | Duplicate selected query into My Vault |
| m | Import SQL file into the personal editor |
| s | Export selected SQL to a new file |
| x | Export personal backup |
| i | Import personal backup |
| q | Quit |

Built-in examples are read-only; duplicate one to customize it. Copy requests
use the terminal OSC 52 clipboard mechanism. Some terminals or tmux
configurations block OSC 52; if clipboard copying is unavailable, export the
SQL to a file instead.

The preview also supports selecting portions of the description and highlighted
SQL with the mouse. Drag over the text and press Ctrl+C. This selection uses the
same terminal clipboard transport as the copy shortcut. If OSC 52 is blocked,
hold Shift while dragging (in terminals that use Shift to bypass application
mouse capture) and use your terminal emulator's native copy shortcut, usually
Ctrl+Shift+C on Linux. Native selection may include screen padding or text from
the adjacent pane on multiple lines; use SQL export for an exact complete file. Usage counts track whole-query copy requests (the c shortcut) and successful SQL
exports (including CLI exports), not database execution or verified
clipboard delivery or manual text selections. Recent activity is sorted by the latest recorded action.

## Command line

```sh
queryvault list --search join
queryvault list --dialect postgresql --category Schema
queryvault list --favorites
queryvault list --custom --json
queryvault list --custom --tag practice --sort frequent
queryvault list --recent
queryvault list --reference --dialect postgresql
queryvault show inner-join
queryvault show inner-join --sql
queryvault favorite inner-join
queryvault export-sql inner-join join-example.sql
queryvault add --title 'My practice query' --dialect sqlite --tags 'practice,joins' --file join-example.sql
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

JSON backups contain personal snippets, tags and favorite IDs, not the built-in
catalog or device-local usage history. Version 1 backups remain importable;
v0.2.0 writes version 2 backups. Import merges identical records and favorites, rejects conflicts
without partial changes, and supports backups up to 5 MB. Exports refuse to
overwrite existing files. SQL export saves only the selected query text.

## Upgrading from v0.1.0

Existing QueryVault databases automatically migrate to schema version 2 on first
launch, preserving all saved queries and favorites. Tags initially are empty
and usage starts at zero. Before updating, optionally export a JSON backup from
v0.1.0. Do not run v0.1.0 against an upgraded database; it cannot read schema 2.

## Development

```sh
python -m pip install -e '.[dev]'
python -m pytest -q
python -m ruff check .
```

Tests cover catalog validation, local persistence, favorites, import/export,
CLI commands, migration, tags, usage counting, and headless terminal interactions.

## License

MIT.
