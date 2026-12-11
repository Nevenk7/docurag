# ADR-006: Interfaz Web con Streamlit y desacoplamiento del motor RAG

* **Fecha:** 2026-12-11
* **Estado:** Aceptada

## Contexto
El CLI valida el pipeline técnico, pero para demostraciones de tesis y uso por personal administrativo se requiere una interfaz gráfica que permita subir múltiples PDFs y consultar en formato conversacional viendo la evidencia original.

## Decisiones
1. **Streamlit (`app.py`):** Permite levantar una interfaz web completa en Python puro sin mantener un frontend separado en JavaScript, ideal para prototipos de ciencia de datos.
2. **Desacoplamiento (`query_archive`):** Se separó la lógica de búsqueda y generación de la salida por consola (`ask_archive`), permitiendo que tanto el CLI como la Web consuman el mismo núcleo RAG.
