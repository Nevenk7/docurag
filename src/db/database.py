import os
import psycopg
from pgvector.psycopg import register_vector
from dotenv import load_dotenv

load_dotenv()

def get_connection():
    db_url = os.getenv("DATABASE_URL")
    if not db_url:
        raise ValueError("No se encontró DATABASE_URL en el archivo .env")
    conn = psycopg.connect(db_url)
    register_vector(conn)
    return conn

def init_db():
    with get_connection() as conn:
        with conn.cursor() as cur:
            cur.execute("CREATE EXTENSION IF NOT EXISTS vector;")
            cur.execute("""
                CREATE TABLE IF NOT EXISTS documents (
                    id SERIAL PRIMARY KEY,
                    filename TEXT NOT NULL,
                    file_hash TEXT UNIQUE NOT NULL,
                    total_pages INTEGER NOT NULL,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                );
            """)
            cur.execute("""
                CREATE TABLE IF NOT EXISTS document_chunks (
                    id SERIAL PRIMARY KEY,
                    document_id INTEGER REFERENCES documents(id) ON DELETE CASCADE,
                    page_number INTEGER NOT NULL,
                    chunk_index INTEGER NOT NULL,
                    content TEXT NOT NULL,
                    embedding vector(768)
                );
            """)
            # Índice HNSW para búsquedas vectoriales rápidas por similitud de coseno
            cur.execute("""
                CREATE INDEX IF NOT EXISTS idx_chunks_embedding
                ON document_chunks
                USING hnsw (embedding vector_cosine_ops);
            """)
            # Columna generada para búsqueda léxica en español (Full-Text Search)
            cur.execute("""
                ALTER TABLE document_chunks
                ADD COLUMN IF NOT EXISTS tsv tsvector
                GENERATED ALWAYS AS (to_tsvector('spanish', content)) STORED;
            """)
            # Índice GIN para acelerar búsquedas exactas de palabras clave y folios
            cur.execute("""
                CREATE INDEX IF NOT EXISTS idx_chunks_tsv
                ON document_chunks
                USING GIN (tsv);
            """)
        conn.commit()
    print("Base de datos inicializada correctamente (tablas, HNSW y GIN listos).")

if __name__ == "__main__":
    init_db()
