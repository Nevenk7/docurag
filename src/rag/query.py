import os
import sys
from google import genai
from src.db.database import get_connection
from src.rag.embeddings import get_embedding

_client = genai.Client(api_key=os.getenv("GEMINI_API_KEY"))

def search_similar_chunks(question: str, top_k: int = 4) -> list[dict]:
    """Busca los fragmentos más similares en pgvector usando distancia de coseno."""
    query_vector = get_embedding(question, task_type="RETRIEVAL_QUERY")

    with get_connection() as conn:
        with conn.cursor() as cur:
            cur.execute(
                """
                SELECT
                    d.filename,
                    c.page_number,
                    c.content,
                    1 - (c.embedding <=> %s::vector) AS similarity
                FROM document_chunks c
                JOIN documents d ON d.id = c.document_id
                ORDER BY c.embedding <=> %s::vector
                LIMIT %s;
                """,
                (query_vector, query_vector, top_k),
            )
            rows = cur.fetchall()

    return [
        {
            "filename": r[0],
            "page_number": r[1],
            "content": r[2],
            "similarity": float(r[3]),
        }
        for r in rows
    ]

def query_archive(question: str, top_k: int = 4) -> dict:
    """Ejecuta el flujo RAG completo y devuelve respuesta + fuentes estructuradas."""
    chunks = search_similar_chunks(question, top_k=top_k)

    if not chunks:
        return {
            "answer": "No hay documentos indexados en la base de datos.",
            "sources": [],
        }

    context_blocks = [
        f"[Fragmento {i} | Archivo: {ch['filename']} | Página: {ch['page_number']}]\n{ch['content']}"
        for i, ch in enumerate(chunks, start=1)
    ]
    context_text = "\n\n".join(context_blocks)

    prompt = f"""Eres un asistente de investigación documental estricto.
Responde la pregunta del usuario utilizando ÚNICAMENTE la información contenida en los fragmentos proporcionados.

Reglas obligatorias:
1. Cada dato o afirmación debe incluir su cita exacta al final usando el formato: [NombreArchivo, Pág. X].
2. Si la respuesta no aparece en los fragmentos, responde exactamente: "No se encontró información suficiente en los documentos indexados."
3. No inventes datos ni uses conocimiento externo.

FRAGMENTOS DEL ARCHIVO:
{context_text}

PREGUNTA:
{question}
"""

    response = _client.models.generate_content(
        model="gemini-3.5-flash-lite",
        contents=prompt,
    )

    return {
        "answer": response.text.strip(),
        "sources": chunks,
    }

def ask_archive(question: str, top_k: int = 4) -> None:
    result = query_archive(question, top_k=top_k)

    print("\n=== RESPUESTA ===")
    print(result["answer"])

    if result["sources"]:
        print("\n=== FUENTES CONSULTADAS (Top-K) ===")
        for ch in result["sources"]:
            print(f"  - {ch['filename']} (Pág. {ch['page_number']}) | Similitud: {ch['similarity']:.3f}")

if __name__ == "__main__":
    if len(sys.argv) < 2:
        print('Uso: python -m src.rag.query "Tu pregunta aquí"')
        sys.exit(1)

    ask_archive(" ".join(sys.argv[1:]))
