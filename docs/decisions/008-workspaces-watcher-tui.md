# ADR-008: Workspaces autorizados, Watcher automático y TUI en Textual (v2.0)

* **Fecha:** 2026-12-15
* **Estado:** Aceptada

## Contexto
En `v1.x` la ingesta requería subir archivos manualmente vía CLI o navegador. Para un flujo de trabajo local-first en Linux, resulta más natural autorizar carpetas específicas y dejar que el sistema detecte e indexe archivos compatibles de forma automática.

## Decisiones
1. **Workspaces declarativos (`docurag.toml`):** Se centralizan las rutas autorizadas, extensiones soportadas (`.pdf`, `.md`, `.txt`) y directorios ignorados usando `tomllib` nativo de Python.
2. **Watcher desacoplado (`watchdog`):** `src/ingest/watcher.py` monitorea cambios en segundo plano con *debounce* (1.5 s) para evitar eventos duplicados al guardar, reutilizando la deduplicación por SHA-256 del pipeline.
3. **Interfaz TUI nativa (`Textual`):** `tui.py` ofrece navegación de archivos y chat RAG híbrido por teclado con `ansi_color=True` y fondos transparentes para heredar el tema y la transparencia de la terminal.
