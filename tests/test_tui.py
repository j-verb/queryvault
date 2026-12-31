import asyncio

from textual.widgets import DataTable, Input, TextArea

from queryvault.store import Vault
from queryvault.tui import QueryVaultApp


def test_keyboard_workflow(tmp_path):
    async def run():
        with Vault(tmp_path / "vault.db") as vault:
            app = QueryVaultApp(vault)
            async with app.run_test(size=(100, 32)) as pilot:
                await pilot.pause()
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
                await pilot.press("ctrl+s")
                await pilot.pause()
                q = vault.custom_queries()[0]
                assert app.selected_id == q.id
                assert q.sql == "SELECT 1;"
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
                await pilot.press("d")
                await pilot.pause()
                await pilot.click("#delete")
                await pilot.pause()
                assert vault.custom_queries() == ()

    asyncio.run(run())
