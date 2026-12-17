# ADR-010: Suite de evaluación (Recall@K / MRR) y Reranker local en CPU (FlashRank)

* **Fecha:** 2026-12-17
* **Estado:** Aceptada

## Contexto
La recuperación híbrida con RRF combina similitud vectorial (`pgvector`) y coincidencia léxica (`tsvector`), pero los *bi-encoders* calculan los embeddings de la pregunta y del fragmento de forma independiente. En corpus con múltiples documentos de un mismo dominio, esto puede introducir fragmentos parcialmente relevantes dentro del Top-K enviado al LLM. Además, ajustar el motor sin métricas objetivas impide validar si cada cambio mejora realmente la precisión.

## Decisiones
1. **Suite de evaluación reproducible (`evals/eval.py`):** Se implementa un benchmark que compara estrategias de recuperación sobre un conjunto declarado en `evals/dataset.json`, midiendo **Recall@K**, **MRR@K** y latencia promedio sin consumir cuota de generación del LLM.
2. **Recuperación en dos etapas (*Two-Stage Retrieval*):** `search_similar_chunks()` amplía la primera etapa a un mínimo de 16 candidatos fusionados por RRF y los pasa a un *cross-encoder* que evalúa conjuntamente la pareja `(pregunta, fragmento)` antes de recortar al Top-K final.
3. **Motor `FlashRank` con `ms-marco-MultiBERT-L-12` (`src/rag/reranker.py`):**
   * Corre 100% en CPU mediante ONNX cuantizado (~150 MB), sin requerir PyTorch ni GPU dedicada.
   * Soporta más de 100 idiomas (incluido español).
   * Se carga de forma perezosa (*lazy loading*) y se almacena en `.cache/flashrank` (excluido de Git) para mantener el arranque instantáneo de la TUI.

## Consecuencias
* Mayor precisión y ordenamiento del contexto entregado a Gemini (mejor MRR en consultas ambiguas o multi-documento).
* Incremento controlado de latencia en CPU por consulta, medible directamente en la tabla comparativa de `evals/eval.py`.
