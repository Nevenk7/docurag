# ADR-004: Estrategia de Chunking y Embeddings con Gemini

* **Fecha:** 2026-12-11
* **Estado:** Aceptada

## Contexto
Los documentos extraídos pueden tener múltiples páginas. Pasar páginas completas como un solo vector diluye la precisión semántica, mientras que fragmentos demasiado cortos pierden contexto.

## Decisiones
1. **Chunking con solapamiento (`600` chars / `100` overlap):** Divide el texto respetando límites de palabras para mantener coherencia en párrafos y preservar datos clave (fechas, montos, cuentas) aunque caigan cerca de un corte.
2. **Modelo de Embeddings (`gemini-embedding-001` a `768` dimensiones):** Se usa reducción de dimensionalidad nativa (`output_dimensionality=768`) diferenciando `RETRIEVAL_DOCUMENT` al indexar y `RETRIEVAL_QUERY` al consultar, lo que mejora la relevancia de la búsqueda por coseno.
