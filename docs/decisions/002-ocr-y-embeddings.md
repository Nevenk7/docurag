# ADR-002: RapidOCR (CPU) y vectores de 768 dimensiones con índice HNSW

* **Fecha:** 2026-12-11
* **Estado:** Aceptada

## Contexto
Se requiere extraer texto de documentos históricos escaneados en un equipo sin GPU dedicada y almacenar sus representaciones vectoriales en PostgreSQL para búsquedas rápidas.

## Decisiones
1. **Motor OCR (`rapidocr-onnxruntime`):** Se eligió sobre Tesseract tradicional porque maneja mejor texto inclinado o con ruido de escaneo manteniendo una ejecución rápida en CPU mediante ONNX Runtime.
2. **Dimensiones de Embeddings (`768`):** Se fija el tamaño del vector en `vector(768)` (compatible con los modelos de embedding de Gemini), equilibrando precisión semántica y consumo de memoria.
3. **Índice Vectorial (`HNSW` con `vector_cosine_ops`):** Se utiliza HNSW en lugar de IVFFlat porque no requiere un entrenamiento previo con datos existentes y ofrece búsquedas aproximadas rápidas desde el primer documento.
