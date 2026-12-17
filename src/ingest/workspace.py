import tomllib
from pathlib import Path
from src.db.database import get_connection
from src.ingest.pdf_loader import get_file_hash

CONFIG_PATH = Path("docurag.toml")


def load_workspace_config() -> dict:
    if not CONFIG_PATH.exists():
        raise FileNotFoundError("No se encontró docurag.toml en la raíz del proyecto.")
    with open(CONFIG_PATH, "rb") as f:
        return tomllib.load(f)["workspaces"]


def infer_collection(file_path: Path, base_paths: list[Path] | None = None) -> str:
    """Devuelve el nombre de la subcarpeta inmediata dentro del workspace, o 'general'."""
    resolved = file_path.resolve()
    if base_paths is None:
        cfg = load_workspace_config()
        base_paths = [Path(p).expanduser().resolve() for p in cfg.get("paths", [])]

    for base in base_paths:
        try:
            rel = resolved.relative_to(base)
            return rel.parts[0] if len(rel.parts) > 1 else "general"
        except ValueError:
            continue
    return "general"


def get_indexed_docs() -> dict[str, tuple[int, str]]:
    """Devuelve un mapa {file_hash: (document_id, collection)}."""
    with get_connection() as conn:
        with conn.cursor() as cur:
            cur.execute("SELECT file_hash, id, collection FROM documents;")
            return {row[0]: (row[1], row[2]) for row in cur.fetchall()}


def scan_workspaces() -> list[dict]:
    """Escanea las carpetas autorizadas, clasifica archivos y sincroniza colecciones."""
    cfg = load_workspace_config()
    supported = {ext.lower() for ext in cfg.get("supported_extensions", [])}
    ignored = set(cfg.get("ignore_dirs", []))
    base_paths = [Path(p).expanduser().resolve() for p in cfg.get("paths", [])]
    indexed_docs = get_indexed_docs()

    discovered = []
    updates: list[tuple[str, int]] = []

    for base_path in base_paths:
        if not base_path.exists():
            continue

        for file_path in base_path.rglob("*"):
            if not file_path.is_file():
                continue
            if any(part in ignored for part in file_path.parts):
                continue
            if file_path.suffix.lower() not in supported:
                continue

            file_hash = get_file_hash(file_path)
            collection = infer_collection(file_path, base_paths)
            doc_entry = indexed_docs.get(file_hash)
            doc_id = doc_entry[0] if doc_entry else None

            if doc_entry and doc_entry[1] != collection:
                updates.append((collection, doc_id))

            discovered.append({
                "path": file_path,
                "name": file_path.name,
                "ext": file_path.suffix.lower(),
                "collection": collection,
                "status": "indexed" if doc_id is not None else "pending",
                "doc_id": doc_id,
                "hash": file_hash,
            })

    if updates:
        with get_connection() as conn:
            with conn.cursor() as cur:
                cur.executemany("UPDATE documents SET collection = %s WHERE id = %s;", updates)
            conn.commit()

    return sorted(discovered, key=lambda x: (x["collection"].lower(), x["status"], x["name"].lower()))


def prune_orphans() -> list[str]:
    """Elimina de PostgreSQL los documentos que ya no existen en ningún workspace autorizado."""
    current_files = scan_workspaces()
    active_hashes = {f["hash"] for f in current_files}

    with get_connection() as conn:
        with conn.cursor() as cur:
            cur.execute("SELECT id, filename, file_hash FROM documents;")
            db_docs = cur.fetchall()

            orphans = [(doc_id, name) for doc_id, name, fhash in db_docs if fhash not in active_hashes]
            if not orphans:
                return []

            orphan_ids = [doc_id for doc_id, _ in orphans]
            cur.execute("DELETE FROM document_chunks WHERE document_id = ANY(%s);", (orphan_ids,))
            cur.execute("DELETE FROM documents WHERE id = ANY(%s);", (orphan_ids,))
        conn.commit()

    return [name for _, name in orphans]
