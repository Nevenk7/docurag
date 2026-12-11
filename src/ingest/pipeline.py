import sys
from pathlib import Path
from src.db.database import get_connection
from src.ingest.pdf_loader import extract_pdf_pages, get_file_hash
from src.rag.chunker import chunk_text
from src.rag.embeddings import get_embedding

def ingest_pdf(file_path: str | Path):
    path = Path(file_path)
    file_hash = get_file_hash(path)

    with get_connection() as conn:
        with conn.cursor() as cur:
            # 1. Verifica idempotencia (no procesar el mismo PDF dos veces)
            cur.execute("SELECT id FROM documents WHERE file_hash = %s;", (file_hash,))
            existing = cur.fetchone()
            if existing:
                print(f"El archivo '{path.name}' ya fue ingestado anteriormente (doc_id={existing[0]}). Omitiendo.")
                return

            # 2. Extrae páginas (híbrido: nativo + OCR)
            print(f"Extrayendo texto de '{path.name}'...")
            pages = extract_pdf_pages(path)

            # 3. Registra el documento
            cur.execute(
                "INSERT INTO documents (filename, file_hash, total_pages) VALUES (%s, %s, %s) RETURNING id;",
                (path.name, file_hash, len(pages)),
            )
            doc_id = cur.fetchone()[0]

            # 4. Chunking + Embeddings + Inserción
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
    print(f"Ingesta completada: '{path.name}' -> {len(pages)} páginas, {total_chunks} chunks vectorizados.")

if __name__ == "__main__":
    if len(sys.argv) < 2:
        print("Uso: python -m src.ingest.pipeline <ruta_al_pdf>")
        sys.exit(1)
    ingest_pdf(sys.argv[1])
