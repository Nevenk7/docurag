from flashrank import Ranker, RerankRequest

_MODEL_NAME = "ms-marco-MultiBERT-L-12"
_CACHE_DIR = ".cache/flashrank"
_ranker: Ranker | None = None


def _get_ranker() -> Ranker:
    global _ranker
    if _ranker is None:
        _ranker = Ranker(model_name=_MODEL_NAME, cache_dir=_CACHE_DIR)
    return _ranker


def rerank_chunks(question: str, chunks: list[dict], top_k: int = 4) -> list[dict]:
    """Reordena candidatos recuperados por RRF usando un cross-encoder local en CPU."""
    if not chunks:
        return []

    ranker = _get_ranker()
    passages = [
        {"id": idx, "text": ch["content"], "meta": ch}
        for idx, ch in enumerate(chunks)
    ]

    ranked = ranker.rerank(RerankRequest(query=question, passages=passages))

    results: list[dict] = []
    for item in ranked[:top_k]:
        chunk = dict(item["meta"])
        chunk["rerank_score"] = float(item["score"])
        results.append(chunk)

    return results
