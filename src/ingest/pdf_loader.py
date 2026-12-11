import hashlib
from pathlib import Path
import pymupdf  # PyMuPDF
from src.ocr.extractor import extract_text_from_image

def get_file_hash(file_path: Path) -> str:
    """Genera un hash SHA-256 para evitar ingestar el mismo PDF dos veces."""
    hasher = hashlib.sha256()
    with open(file_path, "rb") as f:
        for chunk in iter(lambda: f.read(8192), b""):
            hasher.update(chunk)
    return hasher.hexdigest()

def extract_pdf_pages(file_path: str | Path, min_native_chars: int = 50) -> list[dict]:
    """
    Extrae el texto página por página usando estrategia híbrida:
    - Texto nativo si la página tiene >= min_native_chars caracteres.
    - Renderizado a 250 DPI + OpenCV + RapidOCR si es una página escaneada.
    """
    path = Path(file_path)
    if not path.exists():
        raise FileNotFoundError(f"No se encontró el archivo: {path}")

    pages_data = []
    with pymupdf.open(path) as doc:
        for i, page in enumerate(doc, start=1):
            native_text = page.get_text("text").strip()

            if len(native_text) >= min_native_chars:
                pages_data.append({
                    "page_number": i,
                    "content": native_text,
                    "method": "native",
                })
            else:
                # Renderiza la página como imagen PNG a 250 DPI para el OCR
                pix = page.get_pixmap(dpi=250)
                ocr_text = extract_text_from_image(pix.tobytes("png"))
                pages_data.append({
                    "page_number": i,
                    "content": ocr_text,
                    "method": "ocr",
                })

    return pages_data

if __name__ == "__main__":
    import sys

    if len(sys.argv) < 2:
        print("Uso: python -m src.ingest.pdf_loader <ruta_al_pdf>")
        sys.exit(1)

    pdf_path = Path(sys.argv[1])
    print(f"Procesando: {pdf_path.name} (SHA-256: {get_file_hash(pdf_path)[:12]}...)")
    pages = extract_pdf_pages(pdf_path)

    for p in pages:
        preview = p["content"][:150].replace("\n", " ")
        print(f"  Página {p['page_number']} [{p['method'].upper()}] -> {len(p['content'])} chars | {preview}...")
