# ADR-001: Uso de PostgreSQL + pgvector en Docker como base vectorial

* **Fecha:** 2026-12-11
* **Estado:** Aceptada

## Contexto
El sistema necesita almacenar tanto metadatos relacionales de los documentos digitalizados (nombre de archivo, número de página, fecha de ingesta, estado del OCR) como los vectores (*embeddings*) de cada fragmento de texto para realizar búsquedas semánticas.

## Opciones evaluadas
1. **ChromaDB (local):** Configuración mínima y rápida para prototipos, pero separa los metadatos de una base relacional tradicional y es menos común en entornos empresariales con SQL estricto.
2. **PostgreSQL + extensión `pgvector` (en Docker):** Unifica datos relacionales y vectores en un solo motor ACID, permite filtros SQL complejos combinados con similitud de coseno y es fácilmente reproducible mediante `docker-compose.yml`.

## Decisión
Se elige **PostgreSQL 16 con `pgvector`** desplegado en Docker (puerto local `5435`).

## Consecuencias
* **Positivas:** Arquitectura cercana a producción, consultas híbridas (SQL + búsqueda vectorial) y un solo servicio que administrar.
* **Negativas / Trade-offs:** Requiere tener Docker corriendo para desarrollar y gestionar explícitamente el esquema de tablas e índices vectoriales.
