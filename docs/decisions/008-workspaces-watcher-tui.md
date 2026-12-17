# ADR-008: Workspaces autorizados, Colecciones, Watcher y TUI en Textual (v2.0)

* **Fecha:** 2026-12-17
* **Estado:** Aceptada

## Contexto
En `v1.x` la ingesta requería subir archivos manualmente vía CLI o navegador, y las consultas solo operaban sobre el archivo completo o un único documento. Para un flujo de trabajo local-first en Linux con múltiples temas, se requiere autorizar carpetas específicas, detectar e indexar archivos compatibles automáticamente, filtrar por colecciones y operar desde una interfaz nativa en terminal.

## Decisiones
1. **Workspaces declarativos (`docurag.toml`):** Se centralizan las rutas autorizadas, extensiones soportadas (`.pdf`, `.md`, `.txt`) y directorios ignorados mediante `tomllib` nativo de Python.
2. **Colecciones automáticas por carpeta:** Se añade la columna `collection` (con índice B-Tree) en la tabla `documents` de PostgreSQL, inferida de la subcarpeta inmediata del workspace y filtrada directamente dentro de los CTEs de búsqueda vectorial y léxica (RRF).
3. **Watcher desacoplado (`watchdog`):** `src/ingest/watcher.py` monitorea archivos nuevos o modificados en segundo plano con *debounce* (1.5 s) para evitar eventos duplicados al guardar, reutilizando la deduplicación por SHA-256 del pipeline.
4. **Interfaz TUI nativa transparente (`Textual`):** `tui.py` ofrece navegación en árbol estilo `broot` y chat RAG híbrido por teclado con `ansi_color=True` y fondos transparentes para heredar el estilo de la terminal, integrando atajos de alcance por archivo (`f`), carpeta (`g`) y global (`t`).
