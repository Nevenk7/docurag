def chunk_text(text: str, chunk_size: int = 600, overlap: int = 100) -> list[str]:
    """Divide un texto en fragmentos con solapamiento respetando espacios."""
    text = " ".join(text.split())  # Normaliza saltos de línea y espacios múltiples
    if not text:
        return []

    chunks = []
    start = 0
    text_len = len(text)

    while start < text_len:
        end = start + chunk_size
        if end < text_len:
            # Busca el último espacio antes del límite para no cortar palabras
            last_space = text.rfind(" ", start, end)
            if last_space > start:
                end = last_space

        chunk = text[start:end].strip()
        if chunk:
            chunks.append(chunk)

        if end >= text_len:
            break
        start = max(end - overlap, start + 1)

    return chunks
