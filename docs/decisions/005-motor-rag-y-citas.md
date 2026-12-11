# ADR-005: Motor RAG con citas estrictas y prevención de alucinaciones

* **Fecha:** 2026-12-11
* **Estado:** Aceptada

## Contexto
En archivos históricos y administrativos, una respuesta sin fuente verificable o con datos inventados invalida el sistema.

## Decisiones
1. **Búsqueda vectorial (`top_k = 4` con distancia de coseno `<=>`):** Recupera los 4 fragmentos más cercanos junto con sus metadatos (`filename`, `page_number`) y puntaje de similitud.
2. **Grounding estricto en el prompt:** Se instruye a `gemini-3.5-flash-lite` a responder exclusivamente con los fragmentos recuperados, exigir citas `[Archivo, Pág. X]` y rechazar preguntas fuera de contexto.
