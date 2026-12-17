# Arquitectura de DocuRAG

DocuRAG es un motor local-first de ingesta documental, OCR y recuperación híbrida (RAG) diseñado bajo una **arquitectura por capas** con garantía estricta de **solo lectura** sobre el sistema de archivos del usuario.

## Diagrama de Capas y Flujo de Datos

```text
+-------------------------------------------------------------------+
|  CAPA DE PRESENTACIÓN                                             |
|  tui.py (Textual TUI)                                             |
|  - Renderiza árbol de workspaces, chat y filtros (f / g / t)      |
|  - Lanza workers en segundo plano; NO contiene SQL ni lógica RAG  |
+-------------------------------+-----------------------------------+
                                | llama a
                                v
+-------------------------------+-----------------------------------+
|  CAPA DE APLICACIÓN / DOMINIO                                     |
|                                                                   |
|  src/ingest/ (Ingesta)             src/rag/ (Recuperación)        |
|  - workspace.py (escaneo/purga)    - embeddings.py (Gemini 768d)  |
|  - watcher.py (watchdog events)    - query.py (RRF + generación)  |
|  - pipeline.py (orquestación)      - reranker.py (FlashRank CPU)  |
|  - pdf_loader.py (PyMuPDF/OCR)                                    |
+---------------+-------------------------------+-------------------+
                | lee (solo lectura)            | consulta / persiste
                v                               v
+-------------------------------+   +-------------------------------+
|  SISTEMA DE ARCHIVOS (SSOT)   |   |  CAPA DE DATOS (src/db/)      |
|  docurag.toml -> workspaces   |   |  database.py -> PostgreSQL    |
|  (.pdf, .md, .txt)            |   |  - pgvector (índice HNSW)     |
|                               |   |  - tsvector (índice GIN)      |
+-------------------------------+   +-------------------------------+
