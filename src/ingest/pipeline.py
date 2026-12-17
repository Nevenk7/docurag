import sys
from src.ingest.workspace import infer_collection
from pathlib import Path
from src.db.database import get_connection
from src.ingest.pdf_loader import extract_pdf_pages, get_file_hash
from src.rag.chunker import chunk_text
from src.rag.embeddings import get_embedding

def extract_document_pages(path: Path) -> list[dict]:
    """Enruta la extracción según la extensión del archivo."""
    ext = path.suffix.lower()
    if ext == ".pdf":
        return extract_pdf_pages(path)
    if ext in {".md", ".txt"}:
        content = path.read_text(encoding="utf-8", errors="ignore").strip()
        return [{"page_number": 1, "content": content, "method": "text"}] if content else []
    raise ValueError(f"Formato no soportado: {ext}")

def ingest_file(file_path: str | Path) -> str:
    """Ingesta un archivo compatible (.pdf, .md, .txt) en PostgreSQL + pgvector."""
    path = Path(file_path)
    file_hash = get_file_hash(path)

    with get_connection() as conn:
        with conn.cursor() as cur:
            cur.execute("SELECT id FROM documents WHERE file_hash = %s;", (file_hash,))
            existing = cur.fetchone()
            if existing:
                return f"Omitido (ya indexado): {path.name}"

            pages = extract_document_pages(path)
            if not pages:
                return f"Omitido (sin texto extraíble): {path.name}"

            collection = infer_collection(path)
            cur.execute(
                "INSERT INTO documents (filename, file_hash, total_pages, collection) VALUES (%s, %s, %s, %s) RETURNING id;",
                (path.name, file_hash, len(pages), collection),
            )
            
            doc_id = cur.fetchone()[0]

            total_chunks = 0
            for page in pages:
                chunks = chunk_text(page["content"])
                for idx, chunk in enumerate(chunks):
                    vector = get_embedding(chunk, task_type="RETRIEVAL_DOCUMENT")
                    cur.execute(
                        """
                        INSERT INTO document_chunks (document_id, page_number, chunk_index, content, embedding)
                        VALUES (%s, %s, %s, %s, %s);
                        """,
                        (doc_id, page["page_number"], idx, chunk, vector),
                    )
                    total_chunks += 1

        conn.commit()
    return f"Indexado: {path.name} ({len(pages)} págs, {total_chunks} chunks)"

# Alias para mantener compatibilidad con app.py (Streamlit)
ingest_pdf = ingest_file

if __name__ == "__main__":
    if len(sys.argv) < 2:
        print("Uso: python -m src.ingest.pipeline <ruta_al_archivo>")
        sys.exit(1)
    print(ingest_file(sys.argv[1]))
