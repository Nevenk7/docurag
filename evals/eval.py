import json
import sys
import time
from pathlib import Path
from rich.console import Console
from rich.table import Table

from src.db.database import get_connection
from src.rag.embeddings import get_embedding
from src.rag.query import search_similar_chunks

DATASET_PATH = Path("evals/dataset.json")
TOP_K = 4


def _search_vector_only(question: str, top_k: int, collection: str | None) -> list[dict]:
    query_vector = get_embedding(question, task_type="RETRIEVAL_QUERY")
    with get_connection() as conn:
        with conn.cursor() as cur:
            cur.execute(
                """
                SELECT d.filename, c.page_number
                FROM document_chunks c
                JOIN documents d ON d.id = c.document_id
                WHERE (%s::text IS NULL OR d.collection = %s::text)
                ORDER BY c.embedding <=> %s::vector
                LIMIT %s;
                """,
                (collection, collection, query_vector, top_k),
            )
            return [{"filename": r[0], "page_number": r[1]} for r in cur.fetchall()]


def _search_lexical_only(question: str, top_k: int, collection: str | None) -> list[dict]:
    with get_connection() as conn:
        with conn.cursor() as cur:
            cur.execute(
                """
                SELECT d.filename, c.page_number
                FROM document_chunks c
                JOIN documents d ON d.id = c.document_id
                WHERE c.tsv @@ websearch_to_tsquery('spanish', %s)
                  AND (%s::text IS NULL OR d.collection = %s::text)
                ORDER BY ts_rank_cd(c.tsv, websearch_to_tsquery('spanish', %s)) DESC
                LIMIT %s;
                """,
                (question, collection, collection, question, top_k),
            )
            return [{"filename": r[0], "page_number": r[1]} for r in cur.fetchall()]


def _first_match_rank(results: list[dict], expected_file: str, expected_page: int | None) -> int | None:
    target = expected_file.lower()
    for rank, item in enumerate(results, start=1):
        if item["filename"].lower() == target:
            if expected_page is None or item["page_number"] == expected_page:
                return rank
    return None


def evaluate_mode(name: str, search_fn, cases: list[dict], top_k: int) -> dict:
    hits = 0
    rr_sum = 0.0
    latencies_ms = []
    misses = []

    for case in cases:
        t0 = time.perf_counter()
        results = search_fn(case["question"], top_k, case.get("collection"))
        elapsed_ms = (time.perf_counter() - t0) * 1000
        latencies_ms.append(elapsed_ms)

        rank = _first_match_rank(results, case["expected_filename"], case.get("expected_page"))
        if rank is not None:
            hits += 1
            rr_sum += 1.0 / rank
        else:
            misses.append(case["question"])

    total = len(cases)
    return {
        "mode": name,
        "recall": (hits / total) * 100 if total else 0.0,
        "mrr": rr_sum / total if total else 0.0,
        "avg_ms": sum(latencies_ms) / total if total else 0.0,
        "hits": hits,
        "total": total,
        "misses": misses,
    }


def main() -> None:
    if not DATASET_PATH.exists():
        print(f"No se encontró {DATASET_PATH}")
        sys.exit(1)

    cases = json.loads(DATASET_PATH.read_text(encoding="utf-8"))
    console = Console()
    console.print(f"\n[bold cyan]DocuRAG Eval[/] · {len(cases)} consultas · Top-{TOP_K}\n")

    modes = [
            ("Solo Vectorial (pgvector)", _search_vector_only),
            ("Solo Léxico (FTS)", _search_lexical_only),
            (
                "Híbrido (RRF)",
                lambda q, k, col: search_similar_chunks(q, top_k=k, collection=col, use_rerank=False),
            ),
            (
                "Híbrido (RRF) + Reranker",
                lambda q, k, col: search_similar_chunks(q, top_k=k, collection=col, use_rerank=True),
            ),
        ]
    
    summary = [evaluate_mode(name, fn, cases, TOP_K) for name, fn in modes]

    table = Table(title="Benchmark de Recuperación (Línea Base)", border_style="#4C566A")
    table.add_column("Estrategia", style="bold")
    table.add_column(f"Recall@{TOP_K}", justify="right")
    table.add_column(f"MRR@{TOP_K}", justify="right")
    table.add_column("Aciertos", justify="right")
    table.add_column("Latencia prom.", justify="right")

    for row in summary:
        table.add_row(
            row["mode"],
            f"{row['recall']:.1f}%",
            f"{row['mrr']:.3f}",
            f"{row['hits']}/{row['total']}",
            f"{row['avg_ms']:.0f} ms",
        )

    console.print(table)

    # Reporte de fallos del motor híbrido para detectar qué mejorar
    hybrid = summary[-1]
    if hybrid["misses"]:
        console.print("\n[yellow]Consultas falladas en Híbrido (RRF):[/]")
        for q in hybrid["misses"]:
            console.print(f"  - {q}")
    else:
        console.print("\n[green]✓ Todas las consultas acertaron en Híbrido (RRF).[/]")


if __name__ == "__main__":
    main()
