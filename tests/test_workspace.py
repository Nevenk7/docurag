from pathlib import Path
from src.ingest import workspace
from src.ingest.pdf_loader import get_file_hash


def test_infer_collection_root_and_subfolder(tmp_path: Path) -> None:
    base = tmp_path / "workspace"
    root_file = base / "nota.pdf"
    sub_file = base / "Tesis" / "capitulo1.pdf"
    nested_file = base / "Tesis" / "borradores" / "v2.pdf"
    outside_file = tmp_path / "otro" / "externo.pdf"

    assert workspace.infer_collection(root_file, [base]) == "general"
    assert workspace.infer_collection(sub_file, [base]) == "Tesis"
    assert workspace.infer_collection(nested_file, [base]) == "Tesis"
    assert workspace.infer_collection(outside_file, [base]) == "general"


def test_get_file_hash_is_deterministic(tmp_path: Path) -> None:
    f1 = tmp_path / "a.txt"
    f2 = tmp_path / "b.txt"
    f3 = tmp_path / "c.txt"

    f1.write_text("mismo contenido", encoding="utf-8")
    f2.write_text("mismo contenido", encoding="utf-8")
    f3.write_text("contenido distinto", encoding="utf-8")

    assert get_file_hash(f1) == get_file_hash(f2)
    assert get_file_hash(f1) != get_file_hash(f3)


def test_prune_orphans_deletes_only_missing_hashes(monkeypatch) -> None:
    executed: list[tuple[str, tuple | None]] = []
    committed = {"flag": False}

    class FakeCursor:
        def __enter__(self):
            return self

        def __exit__(self, *args):
            return False

        def execute(self, sql, params=None):
            executed.append((sql.strip(), params))

        def fetchall(self):
            return [
                (1, "activo.pdf", "hash_activo"),
                (2, "borrado.pdf", "hash_viejo"),
            ]

    class FakeConn:
        def __enter__(self):
            return self

        def __exit__(self, *args):
            return False

        def cursor(self):
            return FakeCursor()

        def commit(self):
            committed["flag"] = True

    monkeypatch.setattr(workspace, "scan_workspaces", lambda: [{"hash": "hash_activo"}])
    monkeypatch.setattr(workspace, "get_connection", lambda: FakeConn())

    removed = workspace.prune_orphans()

    assert removed == ["borrado.pdf"]
    assert committed["flag"] is True
    delete_queries = [params for sql, params in executed if sql.startswith("DELETE")]
    assert delete_queries == [([2],), ([2],)]
