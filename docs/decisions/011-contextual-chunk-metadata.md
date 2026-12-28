# ADR-011: Inyección de metadatos estructurales en chunks (Contextual Indexing)

* **Fecha:** 2026-12-17
* **Estado:** Aceptada

## Contexto
Los chunks almacenados en `document_chunks` solo contenían el texto crudo extraído de cada página. Cuando un fragmento omite el título del documento o el tema de su carpeta, tanto la búsqueda vectorial (`pgvector`) como la léxica (`tsvector`) y el reranker (`FlashRank`) pierden contexto estructural ante consultas que referencian el archivo o la colección.

## Decisiones
1. **Prefijo contextual unificado (`build_contextual_chunk`):** Cada chunk se enriquece antes de su vectorización e inserción con el encabezado `[Documento: <nombre_limpio> | Carpeta: <colección> | Pág. <N>]`.
2. **Normalización del nombre de archivo:** Se elimina la extensión y se sustituyen guiones (`-`, `_`) por espacios en el encabezado para mejorar la tokenización léxica en español (`tsvector`).
3. **Re-indexación controlada (`force=True`):** Se añade el parámetro opcional `force: bool = False` a `ingest_file()` para permitir regenerar chunks de documentos ya existentes dentro de una misma transacción al iterar sobre estrategias de indexación.

## Consecuencias
* `pgvector`, `FTS` (columna generada desde `content`) y `FlashRank` reciben contexto documental sin alterar el esquema SQL.
* Ligero incremento en el tamaño de cada chunk (~10–15 tokens adicionales por encabezado).

## Observaciones y trabajo pendiente (Benchmark preliminar)
* En el corpus de prueba (4 consultas, Top-4), los 8 tests unitarios pasaron (`pytest`), pero `Híbrido (RRF) + Reranker` registró una ligera caída en `MRR@4` (`1.000` -> `0.875`).
* **Hipótesis pendiente de validar:** Las etiquetas repetitivas del prefijo (`Documento:`, `Carpeta:`, `Pág.`) pueden introducir ruido léxico al *cross-encoder* (`FlashRank`) cuando las preguntas también contienen palabras como *"documento"*.
* **Acción diferida:** Re-evaluar con un prefijo minimalista (ej. `<nombre_limpio> · <colección>`) una vez que se cargue el corpus real de investigación y el dataset de 25 consultas.
