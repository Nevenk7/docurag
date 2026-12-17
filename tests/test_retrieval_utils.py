from evals.eval import _first_match_rank
from src.rag.reranker import rerank_chunks


def test_first_match_rank_by_filename_and_page() -> None:
    results = [
        {"filename": "DocA.pdf", "page_number": 1},
        {"filename": "DocB.pdf", "page_number": 3},
        {"filename": "DocB.pdf", "page_number": 5},
    ]

    # Coincidencia insensible a mayúsculas sin exigir página
    assert _first_match_rank(results, "docb.pdf", None) == 2
    # Coincidencia exacta de archivo + página
    assert _first_match_rank(results, "DocB.pdf", 5) == 3
    # Página inexistente devuelve None
    assert _first_match_rank(results, "DocB.pdf", 9) is None


def test_rerank_chunks_empty_input_returns_empty() -> None:
    assert rerank_chunks("¿qué dice el documento?", [], top_k=4) == []
