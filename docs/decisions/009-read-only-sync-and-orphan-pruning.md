# ADR-009: Sincronización de borrados en solo lectura y purga de huérfanos

* **Fecha:** 2026-12-17
* **Estado:** Aceptada

## Contexto
Al eliminar o mover documentos fuera de los workspaces autorizados, sus registros y fragmentos permanecían en PostgreSQL, generando riesgo de respuestas "fantasma" con fuentes inexistentes. Al mismo tiempo, se evaluó si convenía permitir el borrado de archivos del disco directamente desde la TUI.

## Decisiones
1. **Purga por integridad de hashes (`prune_orphans`):** Se implementa en `src/ingest/workspace.py` una verificación que compara los hashes SHA-256 presentes en disco contra la tabla `documents`, eliminando de PostgreSQL (junto con sus chunks en `document_chunks`) cualquier registro huérfano.
2. **Sincronización reactiva y manual:** `src/ingest/watcher.py` escucha eventos `on_deleted` y `on_moved` para purgar automáticamente en tiempo real, y `tui.py` expone el atajo `d` para sincronizar huérfanos manualmente si se borraron archivos con la aplicación cerrada.
3. **Sin borrado directo desde la TUI (garantía de solo lectura):** DocuRAG **no** modifica ni elimina archivos del sistema de archivos por diseño, bajo tres principios:
   * **Única fuente de verdad (*Single Source of Truth*):** El sistema de archivos gobierna el ciclo de vida de los documentos; la base de datos es únicamente un índice derivado.
   * **Separación de responsabilidades:** DocuRAG es un motor de indexación y recuperación semántica, no un gestor de archivos.
   * **Mínimo privilegio y seguridad:** Evita eliminaciones permanentes por error de teclado en una interfaz controlada por atajos, delegando la papelera, permisos y deshacer al gestor de archivos del sistema operativo.

## Consecuencias
* Se eliminan fragmentos fantasma en futuras consultas RAG sin intervención manual.
* Riesgo nulo de pérdida accidental de documentos originales causada por la aplicación.
