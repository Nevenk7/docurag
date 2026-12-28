from pathlib import Path
import pytest
from src.ingest.pipeline import build_contextual_chunk, extract_document_pages


def test_build_contextual_chunk_normalizes_filename() -> None:
    result = build_contextual_chunk(
        chunk="  El evento inicia a las 19:00.  ",
        filename="guia_servicio-social_2026.pdf",
        collection="Tesis",
        page_number=3,
    )

    assert result == (
        "[Documento: guia servicio social 2026 | Carpeta: Tesis | Pág. 3]\n"
        "El evento inicia a las 19:00."
    )


def test_extract_document_pages_markdown_and_empty(tmp_path: Path) -> None:
    md_file = tmp_path / "notas.md"
    md_file.write_text("# Título\nContenido útil", encoding="utf-8")

    empty_file = tmp_path / "vacio.txt"
    empty_file.write_text("   \n  ", encoding="utf-8")

    pages = extract_document_pages(md_file)
    assert len(pages) == 1
    assert pages[0]["page_number"] == 1
    assert "Contenido útil" in pages[0]["content"]
    assert extract_document_pages(empty_file) == []


def test_extract_document_pages_rejects_unsupported_ext(tmp_path: Path) -> None:
    bad_file = tmp_path / "hoja.xlsx"
    bad_file.write_text("dummy", encoding="utf-8")

    with pytest.raises(ValueError, match="Formato no soportado"):
        extract_document_pages(bad_file)
