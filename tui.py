from pathlib import Path
from textual import work
from textual.app import App, ComposeResult
from textual.binding import Binding
from textual.containers import Horizontal, Vertical
from textual.widgets import DataTable, Footer, Input, RichLog, Static

from src.ingest.pipeline import ingest_file
from src.ingest.watcher import WorkspaceWatcher
from src.ingest.workspace import scan_workspaces
from src.rag.query import query_archive


class DocuRAGTUI(App):
    TITLE = "DocuRAG"
    SUB_TITLE = "Workspace TUI · pgvector + FTS"

    CSS = """
    Screen {
        background: ansi_default;
    }

    #main-layout {
        height: 1fr;
        background: transparent;
    }

    #left-pane {
        width: 38%;
        min-width: 32;
        background: transparent;
        border-right: solid $surface-lighten-2;
        padding: 1;
    }

    #right-pane {
        width: 62%;
        background: transparent;
        padding: 1 2;
    }

    .pane-title {
        color: $text-muted;
        text-style: bold;
        margin-bottom: 1;
    }

    DataTable {
        height: 1fr;
        background: transparent;
        border: round $surface-lighten-2;
    }

    DataTable > .datatable--header {
        background: transparent;
        color: $accent;
        text-style: bold;
    }

    RichLog {
        height: 1fr;
        background: transparent;
        border: round $surface-lighten-2;
        padding: 1;
        margin-bottom: 1;
    }

    Input {
        background: transparent;
        border: round $surface-lighten-2;
    }

    Input:focus {
        border: round $accent;
    }

    Footer {
        background: transparent;
    }
    """

    BINDINGS = [
        Binding("i", "index_selected", "Indexar"),
        Binding("a", "index_all", "Indexar pendientes"),
        Binding("r", "refresh_files", "Re-escanear"),
        Binding("c", "clear_chat", "Limpiar chat"),
        Binding("q", "quit", "Salir"),
    ]

    def __init__(self) -> None:
        super().__init__(ansi_color=True)
        self.workspace_files: list[dict] = []
        self.watcher: WorkspaceWatcher | None = None

    def compose(self) -> ComposeResult:
        with Horizontal(id="main-layout"):
            with Vertical(id="left-pane"):
                yield Static("WORKSPACES AUTORIZADOS", classes="pane-title")
                yield DataTable(id="file-table", cursor_type="row")
            with Vertical(id="right-pane"):
                yield Static("CONSULTA HÍBRIDA (RRF)", classes="pane-title")
                yield RichLog(id="chat-log", highlight=True, markup=True, wrap=True)
                yield Input(placeholder="Escribe tu pregunta y presiona Enter...", id="query-input")
        yield Footer()

    def on_mount(self) -> None:
        table = self.query_one("#file-table", DataTable)
        table.add_columns("Est", "Archivo", "Ext")
        self.refresh_table()

        log = self.query_one("#chat-log", RichLog)
        log.write("[bold cyan]DocuRAG v2.0[/] [dim]· motor híbrido local-first listo.[/]")
        log.write("[dim]Usa ↑/↓ para navegar archivos, 'i' para indexar, o escribe tu consulta abajo.[/]")

        # Inicia el watcher automático en segundo plano
        self.watcher = WorkspaceWatcher(on_detect=self._on_watcher_event)
        watched = self.watcher.start()
        log.write(f"[dim]Watcher activo en {len(watched)} workspace(s).[/]\n")

    def on_unmount(self) -> None:
        if self.watcher:
            self.watcher.stop()

    def _on_watcher_event(self, path: Path) -> None:
        """Se ejecuta en el hilo de watchdog al detectar un archivo nuevo o modificado."""
        self.call_from_thread(self.log_message, f"[cyan]↻ Detectado:[/] {path.name}")
        self.call_from_thread(self.run_ingest_worker, [{"path": path, "name": path.name}])

    def refresh_table(self) -> None:
        self.workspace_files = scan_workspaces()
        table = self.query_one("#file-table", DataTable)
        table.clear()

        for f in self.workspace_files:
            status = "[green]●[/]" if f["status"] == "indexed" else "[yellow]○[/]"
            table.add_row(status, f["name"], f["ext"])

    def log_message(self, text: str) -> None:
        self.query_one("#chat-log", RichLog).write(text)

    # --- Acciones de teclado ---
    def action_refresh_files(self) -> None:
        self.refresh_table()
        self.log_message("[dim]Workspaces re-escaneados.[/]")

    def action_clear_chat(self) -> None:
        self.query_one("#chat-log", RichLog).clear()

    def action_index_selected(self) -> None:
        table = self.query_one("#file-table", DataTable)
        if not self.workspace_files or table.cursor_row is None:
            return
        file_info = self.workspace_files[table.cursor_row]
        self.run_ingest_worker([file_info])

    def action_index_all(self) -> None:
        pending = [f for f in self.workspace_files if f["status"] == "pending"]
        if not pending:
            self.log_message("[dim]No hay archivos pendientes por indexar.[/]")
            return
        self.run_ingest_worker(pending)

    @work(thread=True)
    def run_ingest_worker(self, files: list[dict]) -> None:
        for f in files:
            self.call_from_thread(self.log_message, f"[dim]Procesando {f['name']}...[/]")
            try:
                msg = ingest_file(f["path"])
                self.call_from_thread(self.log_message, f"[green]✓[/] {msg}")
            except Exception as e:
                self.call_from_thread(self.log_message, f"[red]✗ Error en {f['name']}:[/] {e}")
        self.call_from_thread(self.refresh_table)

    # --- Consultas RAG ---
    def on_input_submitted(self, event: Input.Submitted) -> None:
        question = event.value.strip()
        if not question:
            return
        event.input.value = ""
        self.log_message(f"\n[bold]› {question}[/]")
        self.run_query_worker(question)

    @work(thread=True)
    def run_query_worker(self, question: str) -> None:
        self.call_from_thread(self.log_message, "[dim]Consultando índice híbrido...[/]")
        try:
            result = query_archive(question, top_k=4)
            self.call_from_thread(self.log_message, f"\n{result['answer']}\n")
            if result["sources"]:
                sources_line = "  ".join(
                    f"[dim][{s['filename']} p.{s['page_number']} · {s.get('match_type', 'sem')}] [/]"
                    for s in result["sources"]
                )
                self.call_from_thread(self.log_message, sources_line)
        except Exception as e:
            self.call_from_thread(self.log_message, f"[red]Error en consulta:[/] {e}")


if __name__ == "__main__":
    DocuRAGTUI().run()
