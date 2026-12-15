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

def get_indexed_hashes() -> set[str]:
    with get_connection() as conn:
        with conn.cursor() as cur:
            cur.execute("SELECT file_hash FROM documents;")
            return {row[0] for row in cur.fetchall()}

def scan_workspaces() -> list[dict]:
    """Escanea las carpetas autorizadas y clasifica archivos compatibles."""
    cfg = load_workspace_config()
    supported = {ext.lower() for ext in cfg.get("supported_extensions", [])}
    ignored = set(cfg.get("ignore_dirs", []))
    indexed_hashes = get_indexed_hashes()

    discovered = []
    for raw_path in cfg.get("paths", []):
        base_path = Path(raw_path).expanduser().resolve()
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
            discovered.append({
                "path": file_path,
                "name": file_path.name,
                "ext": file_path.suffix.lower(),
                "status": "indexed" if file_hash in indexed_hashes else "pending",
                "hash": file_hash,
            })

    return sorted(discovered, key=lambda x: (x["status"], x["name"].lower()))

if __name__ == "__main__":
    files = scan_workspaces()
    if not files:
        print("No se encontraron archivos compatibles en los workspaces autorizados.")
    else:
        for f in files:
            icon = "[OK]" if f["status"] == "indexed" else "[PENDIENTE]"
            print(f" {icon:11} {f['ext']:5} | {f['path']}")
