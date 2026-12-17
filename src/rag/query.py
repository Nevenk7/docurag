import os
import sys
from google import genai
from src.db.database import get_connection
from src.rag.embeddings import get_embedding
from src.rag.reranker import rerank_chunks

_client = genai.Client(api_key=os.getenv("GEMINI_API_KEY"))


def search_similar_chunks(
    question: str,
    top_k: int = 4,
    rrf_k: int = 60,
    document_id: int | None = None,
    collection: str | None = None,
    use_rerank: bool = True,
) -> list[dict]:
    """
    Búsqueda híbrida en dos etapas:
    1. Recuperación de candidatos en PostgreSQL (pgvector + FTS fusionados con RRF).
    2. Reordenamiento opcional en CPU con cross-encoder local (FlashRank).
    """
    query_vector = get_embedding(question, task_type="RETRIEVAL_QUERY")
    fetch_limit = max(top_k * 4, 16) if use_rerank else top_k

    with get_connection() as conn:
        with conn.cursor() as cur:
            cur.execute(
                """
                WITH semantic_search AS (
                    SELECT
                        c.id,
                        ROW_NUMBER() OVER (ORDER BY c.embedding <=> %s::vector) AS rank
                    FROM document_chunks c
                    JOIN documents d ON d.id = c.document_id
                    WHERE (%s::int IS NULL OR c.document_id = %s::int)
                      AND (%s::text IS NULL OR d.collection = %s::text)
                    ORDER BY c.embedding <=> %s::vector
                    LIMIT 20
                ),
                keyword_search AS (
                    SELECT
                        c.id,
                        ROW_NUMBER() OVER (
                            ORDER BY ts_rank_cd(c.tsv, websearch_to_tsquery('spanish', %s)) DESC
                        ) AS rank
                    FROM document_chunks c
                    JOIN documents d ON d.id = c.document_id
                    WHERE c.tsv @@ websearch_to_tsquery('spanish', %s)
                      AND (%s::int IS NULL OR c.document_id = %s::int)
                      AND (%s::text IS NULL OR d.collection = %s::text)
                    LIMIT 20
                ),
                fused AS (
                    SELECT
                        COALESCE(s.id, k.id) AS chunk_id,
                        COALESCE(1.0 / (%s + s.rank), 0.0) + COALESCE(1.0 / (%s + k.rank), 0.0) AS rrf_score,
                        CASE
                            WHEN s.id IS NOT NULL AND k.id IS NOT NULL THEN 'híbrido'
                            WHEN k.id IS NOT NULL THEN 'léxico'
                            ELSE 'semántico'
                        END AS match_type
                    FROM semantic_search s
                    FULL OUTER JOIN keyword_search k ON s.id = k.id
                )
                SELECT
                    d.filename,
                    c.page_number,
                    c.content,
                    1 - (c.embedding <=> %s::vector) AS similarity,
                    f.rrf_score,
                    f.match_type
                FROM fused f
                JOIN document_chunks c ON c.id = f.chunk_id
                JOIN documents d ON d.id = c.document_id
                ORDER BY f.rrf_score DESC
                LIMIT %s;
                """,
                (
                    query_vector,
                    document_id,
                    document_id,
                    collection,
                    collection,
                    query_vector,
                    question,
                    question,
                    document_id,
                    document_id,
                    collection,
                    collection,
                    rrf_k,
                    rrf_k,
                    query_vector,
                    fetch_limit,
                ),
            )
            rows = cur.fetchall()

    candidates = [
        {
            "filename": r[0],
            "page_number": r[1],
            "content": r[2],
            "similarity": float(r[3]),
            "rrf_score": float(r[4]),
            "match_type": r[5],
        }
        for r in rows
    ]

    if use_rerank and candidates:
        return rerank_chunks(question, candidates, top_k=top_k)

    return candidates


def query_archive(
    question: str,
    top_k: int = 4,
    document_id: int | None = None,
    collection: str | None = None,
    use_rerank: bool = True,
) -> dict:
    """Ejecuta el flujo RAG completo y devuelve respuesta + fuentes estructuradas."""
    chunks = search_similar_chunks(
        question,
        top_k=top_k,
        document_id=document_id,
        collection=collection,
        use_rerank=use_rerank,
    )

    if not chunks:
        return {
            "answer": "No hay documentos indexados para el filtro seleccionado.",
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
            rerank_info = f" | Rerank: {ch['rerank_score']:.3f}" if "rerank_score" in ch else ""
            print(
                f"  - {ch['filename']} (Pág. {ch['page_number']}) "
                f"| Tipo: {ch['match_type']} | RRF: {ch['rrf_score']:.4f} | Sim: {ch['similarity']:.3f}{rerank_info}"
            )


if __name__ == "__main__":
    if len(sys.argv) < 2:
        print('Uso: python -m src.rag.query "Tu pregunta aquí"')
        sys.exit(1)

    ask_archive(" ".join(sys.argv[1:]))
