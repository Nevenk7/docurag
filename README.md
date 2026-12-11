# DocuRAG — Pipeline Local-First de OCR y Búsqueda Semántica

Sistema de digitalización, extracción híbrida de texto (nativo + OCR en CPU) y búsqueda semántica con citas estrictas para archivos históricos y administrativos, construido con **Python**, **PostgreSQL + `pgvector`** y **Gemini**.

## Arquitectura (v1.0)

```mermaid
flowchart LR
    A[PDF Local] --> B{¿Texto nativo >= 50 chars?}
    B -- Sí --> C[PyMuPDF Nativo]
    B -- No --> D[OpenCV + RapidOCR CPU]
    C --> E[Chunking 600c / 100 overlap]
    D --> E
    E --> F[Gemini Embeddings 768d]
    F --> G[(PostgreSQL + pgvector HNSW)]
    H[Pregunta CLI] --> I[Embedding Query]
    I --> G
    G -- Top-K Coseno --> J[Gemini 3.5 Flash-Lite]
    J --> K[Respuesta + Cita Archivo/Pág.]
