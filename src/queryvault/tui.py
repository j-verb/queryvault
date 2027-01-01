"""Keyboard-first SQL library using the Codelex-inspired terminal palette."""

import sqlite3
from dataclasses import replace
from pathlib import Path
from typing import ClassVar

from pygments.lexers import get_lexer_by_name
from rich.syntax import Syntax
from rich.text import Text
from textual.app import App, ComposeResult
from textual.binding import Binding
from textual.containers import Horizontal, Vertical, VerticalScroll
from textual.content import Content
from textual.screen import ModalScreen
from textual.widgets import (
    Button,
    DataTable,
    Footer,
    Header,
    Input,
    Label,
    Select,
    Static,
    Tab,
    Tabs,
    TextArea,
)

from . import __version__
from .model import DIALECTS, MAX_SQL, Query
from .store import Vault

VAULT_TABS = (
    ("My Vault", "vault"),
    ("Favorites", "favorites"),
    ("Recent", "recent"),
    ("SQL Reference", "reference"),
)
DIALECT_COLORS = {"general": "#c8a0ff", "sqlite": "#5bc9ea", "postgresql": "#54d6a1"}


class QueryEditor(ModalScreen[Query | None]):
    CSS = """
    QueryEditor { align: center middle; background: #101820 75%; }
    #editor { width: 90%; max-width: 110; height: 90%; border: round #54d6a1;
              background: #17232e; padding: 1; }
    #editor-title { height: 1; color: #54d6a1; text-style: bold; }
    #editor-sql { height: 12; border: round #405261; }
    #editor-error { color: #f7768e; }
    .buttons { height: 3; }
    """

    BINDINGS: ClassVar = [
        Binding("escape", "cancel", "Cancel"),
        Binding("ctrl+s", "save", "Save", priority=True),
    ]

    def __init__(self, query: Query | None = None, *, new: bool = False) -> None:
        super().__init__()
        self.original = None if new else query
        self.seed = query

    def compose(self) -> ComposeResult:
        q = self.seed
        with VerticalScroll(id="editor"):
            yield Label("Edit personal query" if self.original else "New personal query", id="editor-title")
            yield Label("Title")
            yield Input(value=q.title if q else "", id="editor-name", max_length=120)
            yield Label("Dialect")
            yield Select(
                [(v.title(), v) for v in DIALECTS],
                value=q.dialect if q else "general",
                allow_blank=False,
                id="editor-dialect",
            )
            yield Label("Category")
            yield Input(value=q.category if q else "Personal", id="editor-category", max_length=60)
            yield Label("Tags (comma-separated)")
            yield Input(value=q.tags if q else "", id="editor-tags", max_length=300)
            yield Label("Description")
            yield Input(value=q.description if q else "", id="editor-description", max_length=2000)
            yield Label("SQL (saved as text; never executed)")
            yield TextArea(q.sql if q else "", id="editor-sql", soft_wrap=True)
            yield Static("", id="editor-error")
            with Horizontal(classes="buttons"):
                yield Button("Save", variant="success", id="editor-save")
                yield Button("Cancel", id="editor-cancel")

    def on_mount(self) -> None:
        self.query_one("#editor-name", Input).focus()

    def on_button_pressed(self, event: Button.Pressed) -> None:
        if event.button.id == "editor-save":
            self.action_save()
        elif event.button.id == "editor-cancel":
            self.action_cancel()

    def action_cancel(self) -> None:
        self.dismiss(None)

    def action_save(self) -> None:
        try:
            fields = {
                "title": self.query_one("#editor-name", Input).value.strip(),
                "dialect": str(self.query_one("#editor-dialect", Select).value),
                "category": self.query_one("#editor-category", Input).value.strip(),
                "tags": self.query_one("#editor-tags", Input).value.strip(),
                "description": self.query_one("#editor-description", Input).value.strip(),
                "sql": self.query_one("#editor-sql", TextArea).text.strip(),
            }
            q = replace(self.original, **fields) if self.original else Query.custom(**fields)
            q.validate()
        except ValueError as exc:
            self.query_one("#editor-error", Static).update(Text(str(exc)))
            return
        self.dismiss(q)


class PathDialog(ModalScreen[str | None]):
    CSS = """
    PathDialog { align: center middle; background: #101820 75%; }
    #path-dialog { width: 85%; max-width: 85; height: auto; padding: 1;
                   border: round #54d6a1; background: #17232e; }
    """
    BINDINGS: ClassVar = [Binding("escape", "cancel", "Cancel")]

    def __init__(self, label: str, default: str = "") -> None:
        super().__init__()
        self.label = label
        self.default = default

    def compose(self) -> ComposeResult:
        with Vertical(id="path-dialog"):
            yield Label(self.label)
            yield Input(value=self.default, placeholder="Enter file path", id="path")
            yield Label("Press Enter to confirm · Escape to cancel")

    def on_mount(self) -> None:
        self.query_one(Input).focus()

    def on_input_submitted(self, event: Input.Submitted) -> None:
        if event.value.strip():
            self.dismiss(event.value.strip())

    def action_cancel(self) -> None:
        self.dismiss(None)


class DeleteDialog(ModalScreen[bool]):
    CSS = """
    DeleteDialog { align: center middle; background: #101820 75%; }
    #delete-dialog { width: 80%; max-width: 70; height: auto; padding: 1;
                     border: round #f7768e; background: #17232e; }
    """
    BINDINGS: ClassVar = [Binding("escape", "cancel", "Cancel")]

    def __init__(self, title: str) -> None:
        super().__init__()
        self.title = title

    def compose(self) -> ComposeResult:
        with Vertical(id="delete-dialog"):
            yield Label(Text(f"Delete personal query: {self.title}?"))
            with Horizontal():
                yield Button("Cancel", id="cancel")
                yield Button("Delete", variant="error", id="delete")

    def on_mount(self) -> None:
        self.query_one("#cancel", Button).focus()

    def on_button_pressed(self, event: Button.Pressed) -> None:
        self.dismiss(event.button.id == "delete")

    def action_cancel(self) -> None:
        self.dismiss(False)


class QueryVaultApp(App[None]):
    TITLE = f"QueryVault {__version__}"
    SUB_TITLE = "SQL reference · local only"
    CSS = """
    Screen { background: #101820; color: #c0caf5; }
    Header { background: #17232e; color: #54d6a1; }
    Tabs { background: #17232e; }
    Tab.-active { color: #54d6a1; text-style: bold; }
    #filters, #filters-extra { height: 3; }
    #search { width: 2fr; }
    #category { width: 1fr; }
    #dialect, #tag, #sort { width: 1fr; }
    #result-count { height: 1; padding: 0 1; color: #a1aebb; }
    #main { height: 1fr; }
    #queries { width: 42%; border: round #405261; background: #101820; }
    #preview { width: 58%; border: round #405261; padding: 0 1; }
    #preview-sql { background: #17232e; height: auto; }
    #preview-help { color: #a1aebb; height: auto; }
    #preview-id { color: #a1aebb; margin-top: 1; }
    DataTable > .datatable--cursor { background: #20475d; color: #e8f7ff; }
    Footer { background: #17232e; }
    """
    BINDINGS: ClassVar = [
        Binding("q", "quit", "Quit"),
        Binding("/", "search", "Search"),
        Binding("f", "favorite", "Favorite"),
        Binding("a", "add", "Add"),
        Binding("e", "edit", "Edit"),
        Binding("d", "delete", "Delete"),
        Binding("s", "save_sql", "Save SQL"),
        Binding("c", "copy_sql", "Copy SQL"),
        Binding("b", "duplicate", "Duplicate"),
        Binding("m", "import_sql", "Import SQL"),
        Binding("x", "export", "Backup"),
        Binding("i", "import_backup", "Import"),
        Binding("escape", "focus_list", "Results"),
        Binding("]", "next_tab", "Next tab"),
        Binding("[", "previous_tab", "Prev tab"),
        Binding("j", "down", "Down", show=False),
        Binding("k", "up", "Up", show=False),
    ]

    def __init__(self, vault: Vault) -> None:
        super().__init__()
        self.vault = vault
        self.results: list[Query] = []
        self.selected_id: str | None = None
        self.ready = False

    def compose(self) -> ComposeResult:
        yield Header()
        yield Tabs(*(Tab(title, id=key) for title, key in VAULT_TABS), id="views")
        with Horizontal(id="filters"):
            yield Input(placeholder="Search queries, tags and SQL...", id="search")
            yield Select(
                [("All dialects", "all"), ("General", "general"),
                 ("SQLite", "sqlite"), ("PostgreSQL", "postgresql")],
                value="all", allow_blank=False, id="dialect",
            )
            yield Select(self.category_options(), value="all", allow_blank=False, id="category")
        with Horizontal(id="filters-extra"):
            yield Select(self.tag_options(), value="", allow_blank=False, id="tag")
            yield Select(
                [("Default order", "default"), ("Title A–Z", "title"),
                 ("Most used", "frequent"), ("Recently used", "recent")],
                value="default", allow_blank=False, id="sort",
            )
        yield Static("", id="result-count")
        with Horizontal(id="main"):
            yield DataTable(id="queries", cursor_type="row")
            with VerticalScroll(id="preview"):
                yield Static("", id="query-detail", markup=False)
                yield Static("Drag to select · Ctrl+C · Shift+drag for terminal copy", id="preview-help")
                yield Static("", id="preview-sql", markup=False)
                yield Static("", id="preview-id", markup=False)
        yield Footer()

    def category_options(self) -> list[tuple[str, str]]:
        categories = sorted({q.category for q in self.vault.all()}, key=str.casefold)
        return [("All categories", "all"), *((c, c) for c in categories if c != "all")]

    def tag_options(self) -> list[tuple[str, str]]:
        tags = sorted({t.casefold() for q in self.vault.custom_queries() for t in q.tag_list})
        return [("All tags", ""), *((t, t) for t in tags)]

    def refresh_options(self) -> None:
        self.query_one("#category", Select).set_options(self.category_options())
        self.query_one("#category", Select).value = "all"
        self.query_one("#tag", Select).set_options(self.tag_options())
        self.query_one("#tag", Select).value = ""

    def on_mount(self) -> None:
        table = self.query_one("#queries", DataTable)
        table.add_columns("★", "Uses", "SQL", "Query")
        self.ready = True
        self.refresh_results()
        table.focus()

    def refresh_results(self, preserve: str | None = None) -> None:
        if not self.ready:
            return
        query = self.query_one("#search", Input).value
        view = self.query_one(Tabs).active
        dialect = str(self.query_one("#dialect", Select).value)
        category = str(self.query_one("#category", Select).value)
        tag = str(self.query_one("#tag", Select).value)
        sort = str(self.query_one("#sort", Select).value)
        self.results = self.vault.search(
            query, dialect, category, view == "favorites", view == "vault",
            builtin_only=view == "reference", recent_only=view == "recent", tag=tag,
            sort="recent" if view == "recent" and sort == "default" else sort,
        )
        favs = self.vault.favorites()
        usage = self.vault.usage()
        table = self.query_one("#queries", DataTable)
        table.clear()
        for q in self.results:
            table.add_row(
                Text("★" if q.id in favs else " ", style="#f4c77d"),
                Text(str(usage.get(q.id, (0, ""))[0]), style="#a1aebb"),
                Text(
                    {"general": "SQL", "sqlite": "SQLite", "postgresql": "PG"}[q.dialect],
                    style=DIALECT_COLORS[q.dialect],
                ),
                Text(q.title),
                key=q.id,
            )
        self.query_one("#result-count", Static).update(
            Text(
                f"{len(self.results)} matching · {len(favs)} favorites · "
                f"{len(self.vault.custom_queries())} personal"
            )
        )
        if self.results:
            index = next((i for i, q in enumerate(self.results) if q.id == preserve), 0)
            table.move_cursor(row=index, column=0)
            self.show_query(self.results[index].id)
        else:
            self.selected_id = None
            messages = {
                "vault": "Your vault is empty or no queries match. Press a to add a query, "
                         "m to import a SQL file, or open SQL Reference and press b to duplicate.",
                "favorites": "No matching favorites. Press f on a query to favorite it.",
                "recent": "No matching activity. Copy or export a query to start tracking usage.",
            }
            self.screen.clear_selection()
            self.query_one("#query-detail", Static).update(messages.get(view, "No matching queries."))
            for selector in ("#preview-help", "#preview-sql", "#preview-id"):
                widget = self.query_one(selector, Static)
                widget.display = False
                if selector != "#preview-help":
                    widget.update("")

    def selected(self) -> Query | None:
        if self.selected_id is None:
            return None
        return next((q for q in self.results if q.id == self.selected_id), None)

    def show_query(self, query_id: str) -> None:
        q = next((q for q in self.results if q.id == query_id), None)
        if q is None:
            return
        self.screen.clear_selection()
        self.selected_id = q.id
        favorite = "★ Favorite" if q.id in self.vault.favorites() else ""
        count, last = self.vault.usage().get(q.id, (0, ""))
        last_label = f" · Last used {last[:10]} UTC" if last else ""
        detail = Text()
        detail.append(q.title + "\n", style="bold #54d6a1")
        detail.append(
            f"{q.dialect.upper()} · {q.category} · "
            f"{'Built-in' if q.builtin else 'Personal'} {favorite}\n",
            style="#a1aebb",
        )
        detail.append(f"Uses: {count}{last_label}\n", style="#a1aebb")
        detail.append(f"Tags: {', '.join(q.tag_list) or 'None'}\n", style="#c8a0ff")
        detail.append(q.description or "No description.")
        self.query_one("#query-detail", Static).update(Content.from_rich_text(detail))

        # A Textual Content visual supports mouse selections; Rich Group/Syntax
        # renderables alone do not. Disable lexer whitespace normalization.
        lexer = get_lexer_by_name("sql", stripnl=False, ensurenl=False, tabsize=0)
        highlighted = Syntax(
            q.sql, lexer, theme="monokai", word_wrap=True, background_color="#17232e"
        ).highlight(q.sql)
        if highlighted.plain != q.sql:
            highlighted = Text(q.sql)
        sql = self.query_one("#preview-sql", Static)
        sql.update(Content.from_rich_text(highlighted))
        self.query_one("#preview-id", Static).update(f"ID: {q.id}")
        for selector in ("#preview-help", "#preview-sql", "#preview-id"):
            self.query_one(selector, Static).display = True
        self.query_one("#preview", VerticalScroll).scroll_home(animate=False)

    def on_tabs_tab_activated(self, event: Tabs.TabActivated) -> None:
        self.refresh_results()

    def on_input_changed(self, event: Input.Changed) -> None:
        if event.input.id == "search":
            self.refresh_results()

    def on_select_changed(self, event: Select.Changed) -> None:
        if event.select.id in {"category", "dialect", "tag", "sort"}:
            self.refresh_results(self.selected_id)

    def on_input_submitted(self, event: Input.Submitted) -> None:
        self.action_focus_list()

    def on_data_table_row_highlighted(self, event: DataTable.RowHighlighted) -> None:
        if event.row_key.value:
            self.show_query(event.row_key.value)

    def action_focus_list(self) -> None:
        self.query_one("#queries", DataTable).focus()

    def action_search(self) -> None:
        self.query_one("#search", Input).focus()

    def action_down(self) -> None:
        self.query_one("#queries", DataTable).action_cursor_down()

    def action_up(self) -> None:
        self.query_one("#queries", DataTable).action_cursor_up()

    def _cycle(self, delta: int) -> None:
        tabs = self.query_one(Tabs)
        ids = [key for _, key in VAULT_TABS]
        tabs.active = ids[(ids.index(tabs.active) + delta) % len(ids)]
        self.action_focus_list()

    def action_next_tab(self) -> None:
        self._cycle(1)

    def action_previous_tab(self) -> None:
        self._cycle(-1)

    def action_favorite(self) -> None:
        q = self.selected()
        if q:
            try:
                state = self.vault.toggle_favorite(q.id)
                self.refresh_results(q.id)
                self.notify("Favorite added" if state else "Favorite removed")
            except (ValueError, sqlite3.Error) as exc:
                self.notify(str(exc), severity="error")

    def action_add(self) -> None:
        self.push_screen(QueryEditor(), lambda q: self._save_query(q, False))

    def action_edit(self) -> None:
        q = self.selected()
        if not q:
            return
        if q.builtin:
            self.notify("Built-in queries are read-only; press b to duplicate")
            return
        self.push_screen(QueryEditor(q), lambda updated: self._save_query(updated, True))

    def _save_query(self, query: Query | None, replace_existing: bool) -> None:
        if query is None:
            return
        try:
            self.vault.save(query, replace=replace_existing)
            self.refresh_options()
            self.query_one("#search", Input).value = ""
            self.query_one("#dialect", Select).value = "all"
            self.query_one(Tabs).active = "vault"
            self.refresh_results(query.id)
            self.action_focus_list()
            self.notify("Personal query saved")
        except (ValueError, sqlite3.Error) as exc:
            self.notify(str(exc), severity="error")

    def action_delete(self) -> None:
        q = self.selected()
        if not q:
            return
        if q.builtin:
            self.notify("Built-in queries cannot be deleted")
            return

        def finish(confirmed: bool) -> None:
            if confirmed:
                try:
                    self.vault.delete(q.id)
                    self.refresh_options()
                    self.refresh_results()
                    self.notify("Personal query deleted")
                except (ValueError, sqlite3.Error) as exc:
                    self.notify(str(exc), severity="error")

        self.push_screen(DeleteDialog(q.title), finish)

    def _path_action(self, label: str, default: str, operation) -> None:
        def finish(path: str | None) -> None:
            if path is None:
                return
            try:
                message = operation(path)
                self.notify(message)
            except (OSError, ValueError, sqlite3.Error) as exc:
                self.notify(str(exc), severity="error")

        self.push_screen(PathDialog(label, default), finish)

    def action_copy_sql(self) -> None:
        q = self.selected()
        if q:
            try:
                self.copy_to_clipboard(q.sql)
                self.vault.record_use(q.id)
                self.refresh_results(q.id)
                self.notify("Copy requested; terminal clipboard support may vary")
            except (OSError, ValueError, sqlite3.Error) as exc:
                self.notify(str(exc), severity="error")

    def action_duplicate(self) -> None:
        q = self.selected()
        if q:
            seed = replace(q, title=f"Copy of {q.title}"[:120])
            self.push_screen(QueryEditor(seed, new=True), lambda item: self._save_query(item, False))

    def action_import_sql(self) -> None:
        def finish(path: str | None) -> None:
            if path is None:
                return
            try:
                source = Path(path).expanduser()
                with source.open(encoding="utf-8") as handle:
                    sql = handle.read(MAX_SQL + 1)
                seed = Query.custom(source.stem[:120], "general", "Personal", "", sql)
                self.push_screen(QueryEditor(seed, new=True), lambda item: self._save_query(item, False))
            except (OSError, ValueError) as exc:
                self.notify(str(exc), severity="error")
        self.push_screen(PathDialog("Import SQL file into personal vault (review before saving)"), finish)

    def action_save_sql(self) -> None:
        q = self.selected()
        if q:

            def save(path: str) -> str:
                self.vault.export_sql(q.id, path)
                self.refresh_results(q.id)
                return f"Saved {path}"

            self._path_action("Save SQL to a NEW file (no overwrite)", f"{q.id}.sql", save)

    def action_export(self) -> None:
        def backup(path: str) -> str:
            self.vault.export_backup(path)
            return f"Saved personal backup to {path}"

        self._path_action("Export personal queries and favorites", "queryvault-backup.json", backup)

    def action_import_backup(self) -> None:
        def restore(path: str) -> str:
            count = self.vault.import_backup(path)
            self.refresh_options()
            self.refresh_results()
            return f"Imported {count} new personal queries; favorites merged"

        self._path_action("Import QueryVault JSON backup", "", restore)
