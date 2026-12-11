# ADR-007: Búsqueda Híbrida (pgvector + Full-Text Search) con fusión RRF

* **Fecha:** 2026-12-11
* **Estado:** Aceptada

## Contexto
La búsqueda puramente vectorial captura bien la intención semántica, pero puede perder precisión ante identificadores exactos frecuentes en archivos administrativos (números de cuenta, CLABEs, folios, nombres propios o códigos).

## Decisiones
1. **Columna generada `tsv` (`tsvector` en español) + índice `GIN`:** PostgreSQL mantiene automáticamente el índice léxico sincronizado con `content` sin duplicar lógica en Python ni añadir un motor externo.
2. **Fusión mediante RRF (*Reciprocal Rank Fusion*, `k=60`):** Combina el Top-20 semántico (`<=>`) y el Top-20 léxico (`websearch_to_tsquery`) en una sola consulta SQL con CTEs, priorizando fragmentos que coinciden tanto en significado como en términos exactos.
