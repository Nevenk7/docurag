import time
from pathlib import Path
from typing import Callable
from watchdog.events import FileSystemEvent, FileSystemEventHandler
from watchdog.observers import Observer

from src.ingest.pipeline import ingest_file
from src.ingest.workspace import load_workspace_config


class _WorkspaceHandler(FileSystemEventHandler):
    def __init__(
        self,
        supported_exts: set[str],
        ignored_dirs: set[str],
        on_detect: Callable[[Path], None],
    ) -> None:
        self.supported_exts = supported_exts
        self.ignored_dirs = ignored_dirs
        self.on_detect = on_detect
        self._last_seen: dict[str, float] = {}

    def _handle(self, event: FileSystemEvent) -> None:
        if event.is_directory:
            return
        path = Path(event.src_path).resolve()
        if any(part in self.ignored_dirs for part in path.parts):
            return
        if path.suffix.lower() not in self.supported_exts:
            return

        # Pequeño debounce (1.5s) para evitar eventos duplicados al guardar
        now = time.monotonic()
        key = str(path)
        if now - self._last_seen.get(key, 0.0) < 1.5:
            return
        self._last_seen[key] = now

        self.on_detect(path)

    def on_created(self, event: FileSystemEvent) -> None:
        self._handle(event)

    def on_modified(self, event: FileSystemEvent) -> None:
        self._handle(event)


class WorkspaceWatcher:
    """Vigila las carpetas autorizadas en docurag.toml en segundo plano."""

    def __init__(self, on_detect: Callable[[Path], None]) -> None:
        self.on_detect = on_detect
        self.observer = Observer()

    def start(self) -> list[Path]:
        cfg = load_workspace_config()
        supported = {ext.lower() for ext in cfg.get("supported_extensions", [])}
        ignored = set(cfg.get("ignore_dirs", []))
        handler = _WorkspaceHandler(supported, ignored, self.on_detect)

        watched_paths: list[Path] = []
        for raw_path in cfg.get("paths", []):
            base_path = Path(raw_path).expanduser().resolve()
            if base_path.exists():
                self.observer.schedule(handler, str(base_path), recursive=True)
                watched_paths.append(base_path)

        self.observer.start()
        return watched_paths

    def stop(self) -> None:
        if self.observer.is_alive():
            self.observer.stop()
            self.observer.join(timeout=2)


if __name__ == "__main__":
    def _cli_ingest(path: Path) -> None:
        print(f"[Watcher] Detectado: {path.name}")
        try:
            print(f"[Watcher] {ingest_file(path)}")
        except Exception as e:
            print(f"[Watcher] Error en {path.name}: {e}")

    watcher = WorkspaceWatcher(on_detect=_cli_ingest)
    paths = watcher.start()
    print(f"Vigilando {len(paths)} workspace(s). Presiona Ctrl+C para salir...")
    try:
        while True:
            time.sleep(1)
    except KeyboardInterrupt:
        watcher.stop()
        print("\nWatcher detenido.")
