import asyncio

from textual.widgets import DataTable, Input, Select, Tabs, TextArea

from queryvault.store import Vault
from queryvault.tui import QueryVaultApp


def test_keyboard_workflow(tmp_path):
    async def run():
        with Vault(tmp_path / "vault.db") as vault:
            app = QueryVaultApp(vault)
            async with app.run_test(size=(100, 32)) as pilot:
                await pilot.pause()
                assert app.query_one(Tabs).active == "vault"
                assert app.query_one(DataTable).row_count == 0
                await pilot.press("[")
                await pilot.pause()
                assert app.query_one(Tabs).active == "reference"
                assert app.query_one(DataTable).row_count == 41
                await pilot.press("/")
                app.query_one("#search", Input).value = "inner join"
                await pilot.press("enter")
                await pilot.pause()
                assert app.selected_id == "inner-join"
                await pilot.press("f")
                await pilot.pause()
                assert vault.favorites() == {"inner-join"}
                await pilot.press("a")
                await pilot.pause()
                app.screen.query_one("#editor-name", Input).value = "My snippet"
                app.screen.query_one("#editor-sql", TextArea).load_text("SELECT 1;")
                app.screen.query_one("#editor-tags", Input).value = "practice, sql"
                await pilot.press("ctrl+s")
                await pilot.pause()
                q = vault.custom_queries()[0]
                assert app.selected_id == q.id
                assert q.sql == "SELECT 1;"
                assert q.tag_list == ("practice", "sql")
                assert app.query_one(Tabs).active == "vault"
                await pilot.press("e")
                await pilot.pause()
                app.screen.query_one("#editor-name", Input).value = "Edited snippet"
                await pilot.press("ctrl+s")
                await pilot.pause()
                assert vault.get(q.id).title == "Edited snippet"
                await pilot.press("s")
                await pilot.pause()
                path = tmp_path / "snippet.sql"
                app.screen.query_one("#path", Input).value = str(path)
                await pilot.press("enter")
                await pilot.pause()
                assert path.read_text() == "SELECT 1;\n"
                await pilot.press("c")
                await pilot.pause()
                assert app.clipboard == "SELECT 1;"
                assert vault.usage()[q.id][0] == 2
                app.query_one(Tabs).active = "recent"
                await pilot.pause()
                assert app.selected_id == q.id
                app.query_one(Tabs).active = "vault"
                await pilot.pause()
                app.query_one("#tag", Select).value = "practice"
                await pilot.pause()
                assert app.query_one(DataTable).row_count == 1
                app.action_focus_list()
                await pilot.press("d")
                await pilot.pause()
                await pilot.click("#delete")
                await pilot.pause()
                assert vault.custom_queries() == ()

    asyncio.run(run())


def test_duplicate_and_sql_import(tmp_path):
    async def run():
        path = tmp_path / "practice.sql"
        path.write_text("SELECT 42;")
        with Vault(tmp_path / "vault.db") as vault:
            app = QueryVaultApp(vault)
            async with app.run_test(size=(80, 24)) as pilot:
                await pilot.pause()
                await pilot.press("[")
                await pilot.pause()
                original = app.selected()
                assert original and original.builtin
                await pilot.press("b")
                await pilot.pause()
                assert app.screen.query_one("#editor-sql", TextArea).text == original.sql
                await pilot.press("ctrl+s")
                await pilot.pause()
                personal = vault.custom_queries()[0]
                assert personal.id != original.id and personal.sql == original.sql
                assert app.query_one(Tabs).active == "vault"
                await pilot.press("m")
                await pilot.pause()
                app.screen.query_one("#path", Input).value = str(path)
                await pilot.press("enter")
                await pilot.pause()
                assert app.screen.query_one("#editor-sql", TextArea).text == "SELECT 42;"
                app.screen.query_one("#editor-tags", Input).value = "course"
                await pilot.press("ctrl+s")
                await pilot.pause()
                imported = next(q for q in vault.custom_queries() if q.title == "practice")
                assert imported.sql == "SELECT 42;"
                assert imported.tag_list == ("course",)
                assert app.selected_id == imported.id

    asyncio.run(run())
