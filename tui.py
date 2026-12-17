from collections import defaultdict
from pathlib import Path
from textual import work
from textual.app import App, ComposeResult
from textual.binding import Binding
from textual.containers import Horizontal, Vertical
from textual.widgets import Footer, Input, Label, ListItem, ListView, RichLog

from src.ingest.pipeline import ingest_file
from src.ingest.watcher import WorkspaceWatcher
from src.ingest.workspace import scan_workspaces
from src.rag.query import query_archive
from src.ingest.workspace import prune_orphans, scan_workspaces


class DocuRAGTUI(App):
    TITLE = "DocuRAG"
    SUB_TITLE = "Workspace TUI · pgvector + FTS"

    CSS = """
    Screen {
        background: ansi_default;
        color: #E6EDF3;
    }

    #main-layout {
        height: 1fr;
        background: transparent;
        padding: 1 1 0 1;
    }

    #left-pane {
        width: 38%;
        min-width: 34;
        background: transparent;
        margin-right: 1;
    }

    #right-pane {
        width: 62%;
        background: transparent;
    }

    ListView, RichLog, Input {
        background: transparent;
        border: round #4C566A;
        border-title-align: center;
        border-title-color: #8B949E;
        scrollbar-background: transparent;
        scrollbar-background-hover: transparent;
        scrollbar-background-active: transparent;
        scrollbar-color: #4C566A;
        scrollbar-color-hover: #58A6FF;
        scrollbar-size: 1 1;
    }

    ListView:focus, RichLog:focus, Input:focus {
        border: round #4C566A;
        border-title-color: #8B949E;
    }

    ListView {
        height: 1fr;
        padding: 1 1;
    }

    /* Sin línea blanca lateral y cambio de color limpio a azul al navegar */
    ListItem {
        background: transparent;
        border: none;
        padding: 0 1;
        height: 1;
    }

    ListItem > Label {
        color: #C9D1D9;
    }

    ListView > ListItem.-highlight,
        ListView:focus > ListItem.-highlight {
            background: transparent;
            color: #58A6FF;
            text-style: bold;
        }

        ListView > ListItem.-highlight > Label,
        ListView:focus > ListItem.-highlight > Label {
            color: #58A6FF;
            text-style: bold;
        }
    
    RichLog {
        height: 1fr;
        padding: 1 2;
        margin-bottom: 1;
    }

    Input {
        height: 3;
        color: #E6EDF3;
    }

    Footer {
        background: transparent;
        color: #8B949E;
    }
    """

    BINDINGS = [
        Binding("f", "toggle_file_filter", "Archivo"),
        Binding("g", "toggle_collection_filter", "Carpeta"),
        Binding("t", "clear_filter", "Todos"),
        Binding("i", "index_selected", "Indexar"),
        Binding("a", "index_all", "Pendientes"),
        Binding("r", "refresh_files", "Re-escanear"),
        Binding("c", "clear_chat", "Limpiar"),
        Binding("q", "quit", "Salir"),
        Binding("d", "prune_orphans", "Purgar"),
    ]

    def __init__(self) -> None:
        super().__init__(ansi_color=True)
        self.workspace_files: list[dict] = []
        self.tree_rows: list[dict] = []
        self.watcher: WorkspaceWatcher | None = None
        self.selected_doc_id: int | None = None
        self.selected_doc_name: str | None = None
        self.selected_collection: str | None = None

    def compose(self) -> ComposeResult:
        with Horizontal(id="main-layout"):
            with Vertical(id="left-pane"):
                yield ListView(id="file-list")
            with Vertical(id="right-pane"):
                yield RichLog(id="chat-log", highlight=True, markup=True, wrap=True)
                yield Input(placeholder="Escribe tu pregunta y presiona Enter...", id="query-input")
        yield Footer()

    def on_mount(self) -> None:
        file_list = self.query_one("#file-list", ListView)
        file_list.border_title = "Workspaces"

        chat_log = self.query_one("#chat-log", RichLog)
        chat_log.border_title = "Consulta Híbrida (RRF) · Todos"

        query_input = self.query_one("#query-input", Input)
        query_input.border_title = "Prompt"

        self.refresh_table()

        chat_log.write("[bold #58A6FF]DocuRAG v2.0[/] [dim]· motor híbrido local-first listo.[/]")
        chat_log.write("[dim]'f' filtra archivo · 'g' filtra carpeta · 't' busca en todos.[/]")

        self.watcher = WorkspaceWatcher(
            on_detect=self._on_watcher_event,
            on_delete=self._on_watcher_delete,
        )
        
    def on_unmount(self) -> None:
        if self.watcher:
            self.watcher.stop()

    def _on_watcher_event(self, path: Path) -> None:
        self.call_from_thread(self.log_message, f"[cyan]↻ Detectado:[/] {path.name}")
        self.call_from_thread(self.run_ingest_worker, [{"path": path, "name": path.name}])

    def _on_watcher_delete(self, path: Path) -> None:
            self.call_from_thread(self.log_message, f"[yellow]✕ Eliminado de disco:[/] {path.name}")
            self.call_from_thread(self.run_prune_worker)
        
    def action_prune_orphans(self) -> None:
            self.run_prune_worker()
        
    @work(thread=True)
    def run_prune_worker(self) -> None:
        try:
            removed = prune_orphans()
            if removed:
                self.call_from_thread(
                    self.log_message,
                    f"[yellow]✓ Purgados de PostgreSQL:[/] {', '.join(removed)}",
                )
            else:
                self.call_from_thread(self.log_message, "[dim]Base de datos sincronizada (sin huérfanos).[/]")
        except Exception as e:
            self.call_from_thread(self.log_message, f"[red]Error al purgar:[/] {e}")
        self.call_from_thread(self.refresh_table)    

    def _update_scope_title(self) -> None:
        if self.selected_doc_name:
            scope = f"Archivo: {self.selected_doc_name}"
        elif self.selected_collection:
            scope = f"Carpeta: {self.selected_collection}"
        else:
            scope = "Todos"
        self.query_one("#chat-log", RichLog).border_title = f"Consulta Híbrida (RRF) · {scope}"

    def _current_row(self) -> dict | None:
        file_list = self.query_one("#file-list", ListView)
        if not self.tree_rows or file_list.index is None:
            return None
        if 0 <= file_list.index < len(self.tree_rows):
            return self.tree_rows[file_list.index]
        return None

    def _status_icon(self, f: dict) -> str:
        if f["doc_id"] is not None and f["doc_id"] == self.selected_doc_id:
            return "[bold cyan]◉[/]"
        if self.selected_collection and f["collection"] == self.selected_collection and f["status"] == "indexed":
            return "[bold magenta]◈[/]"
        if f["status"] == "indexed":
            return "[green]●[/]"
        return "[yellow]○[/]"

    def refresh_table(self) -> None:
        file_list = self.query_one("#file-list", ListView)
        prev_index = file_list.index or 0

        self.workspace_files = scan_workspaces()
        self.tree_rows = []
        file_list.clear()

        root_files = [f for f in self.workspace_files if f["collection"] == "general"]
        folders: dict[str, list[dict]] = defaultdict(list)
        for f in self.workspace_files:
            if f["collection"] != "general":
                folders[f["collection"]].append(f)

        folder_names = sorted(folders.keys(), key=str.lower)

        # 1. Archivos en la raíz del workspace
        for i, f in enumerate(root_files):
            is_last_root = (i == len(root_files) - 1) and not folder_names
            branch = "└──" if is_last_root else "├──"
            line = f"[dim]{branch}[/] {self._status_icon(f)} {f['name']}"
            self.tree_rows.append({"type": "file", "collection": "general", "file": f})
            file_list.append(ListItem(Label(line, markup=True)))

        # 2. Subcarpetas con indentación estilo broot
        for f_idx, folder in enumerate(folder_names):
            is_last_folder = f_idx == len(folder_names) - 1
            f_branch = "└──" if is_last_folder else "├──"
            f_prefix = "    " if is_last_folder else "│   "

            folder_icon = "[bold magenta]◈[/]" if self.selected_collection == folder else "[dim]▸[/]"
            folder_line = f"[dim]{f_branch}[/] {folder_icon} [bold]{folder}/[/]"
            self.tree_rows.append({"type": "folder", "collection": folder, "files": folders[folder]})
            file_list.append(ListItem(Label(folder_line, markup=True)))

            files_in_folder = folders[folder]
            for idx, f in enumerate(files_in_folder):
                branch = "└──" if idx == len(files_in_folder) - 1 else "├──"
                line = f"[dim]{f_prefix}{branch}[/] {self._status_icon(f)} {f['name']}"
                self.tree_rows.append({"type": "file", "collection": folder, "file": f})
                file_list.append(ListItem(Label(line, markup=True)))

        if self.tree_rows:
            file_list.index = min(prev_index, len(self.tree_rows) - 1)

    def log_message(self, text: str) -> None:
        self.query_one("#chat-log", RichLog).write(text)

    # --- Acciones de teclado ---
    def action_toggle_file_filter(self) -> None:
        row = self._current_row()
        if not row:
            return
        if row["type"] == "folder":
            self.action_toggle_collection_filter()
            return

        file_info = row["file"]
        if file_info["doc_id"] is None:
            self.log_message(f"[yellow]Primero indexa {file_info['name']} ('i') para filtrarlo.[/]")
            return

        self.selected_collection = None
        if self.selected_doc_id == file_info["doc_id"]:
            self.selected_doc_id = None
            self.selected_doc_name = None
            self.log_message("[dim]Filtro desactivado · buscando en todos.[/]")
        else:
            self.selected_doc_id = file_info["doc_id"]
            self.selected_doc_name = file_info["name"]
            self.log_message(f"[cyan]◉ Alcance fijado en archivo:[/] {file_info['name']}")

        self._update_scope_title()
        self.refresh_table()

    def action_toggle_collection_filter(self) -> None:
        row = self._current_row()
        if not row:
            return
        col = row["collection"]

        self.selected_doc_id = None
        self.selected_doc_name = None
        if self.selected_collection == col:
            self.selected_collection = None
            self.log_message("[dim]Filtro de carpeta desactivado · buscando en todos.[/]")
        else:
            self.selected_collection = col
            self.log_message(f"[magenta]◈ Alcance fijado en carpeta:[/] {col}")

        self._update_scope_title()
        self.refresh_table()

    def action_clear_filter(self) -> None:
        if self.selected_doc_id is not None or self.selected_collection is not None:
            self.selected_doc_id = None
            self.selected_doc_name = None
            self.selected_collection = None
            self._update_scope_title()
            self.refresh_table()
            self.log_message("[dim]Alcance restaurado: Todos los documentos.[/]")

    def action_refresh_files(self) -> None:
        self.refresh_table()
        self.log_message("[dim]Workspaces re-escaneados.[/]")

    def action_clear_chat(self) -> None:
        self.query_one("#chat-log", RichLog).clear()

    def action_index_selected(self) -> None:
        row = self._current_row()
        if not row:
            return
        if row["type"] == "folder":
            pending = [f for f in row["files"] if f["status"] == "pending"]
            if not pending:
                self.log_message(f"[dim]Todos los archivos en {row['collection']}/ ya están indexados.[/]")
                return
            self.run_ingest_worker(pending)
        else:
            self.run_ingest_worker([row["file"]])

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
        scope = self.selected_doc_name or (f"carpeta {self.selected_collection}" if self.selected_collection else "todos")
        self.call_from_thread(self.log_message, f"[dim]Consultando ({scope})...[/]")
        try:
            result = query_archive(
                question,
                top_k=4,
                document_id=self.selected_doc_id,
                collection=self.selected_collection,
            )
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
