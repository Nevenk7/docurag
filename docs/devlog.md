# DevLog — Errores, Soluciones y Preguntas

Registro cronológico de problemas técnicos resueltos y dudas clave durante el desarrollo de `docurag`.

---

## 2026-12-11 — Arranque del proyecto
* **Configuración inicial:** Se aisló PostgreSQL + `pgvector` en el puerto `5433` para no interferir con otras bases de datos locales.

* **Puerto Docker (`5435`):** Se reasignó de `5433` a `5435` porque los puertos `5432`–`5434` ya están en uso por otros contenedores de PostgreSQL en el equipo.
