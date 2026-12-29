# 01 — Sondeo del Estado del Arte y Justificación Técnica

* **Fecha:** 2026-12-29
* **Estado:** Línea base (Semilla de investigación)

## Propósito
Validar si la arquitectura actual de DocuRAG (motor local-first con recuperación híbrida en PostgreSQL + reranking en CPU) mantiene vigencia académica y técnica frente al avance de modelos frontera con ventanas de contexto extensas, y alinear el proyecto con estándares defendibles para una tesis de Ingeniería en Sistemas Computacionales (especialidad en Ciencia de Datos).

---

## 1. Referencia institucional (TecNM)
El sondeo en el Repositorio Institucional del TecNM confirma líneas activas y recientes (incluyendo nivel posgrado) alineadas directamente con DocuRAG:
* Recuperación híbrida de información (búsqueda semántica + léxica) combinada con modelos ligeros.
* Sistemas basados en RAG enfocados en **trazabilidad de datos** y **reproducibilidad experimental**.

Esto valida que el valor académico no reside en entrenar un LLM desde cero, sino en el diseño arquitectónico, el control de alucinaciones y la evaluación empírica reproducible.

---

## 2. Tendencias de ingeniería en producción (GitHub, 2026)
Los proyectos abiertos de referencia orientados a entornos reales muestran un desplazamiento claro respecto a prototipos tempranos:
* **Abandono de frameworks pesados:** Se evita envolver la lógica en abstracciones opacas (LangChain/LlamaIndex) en favor de motores propios, auditables y de pocas dependencias.
* **PostgreSQL como motor unificado:** Uso conjunto de `pgvector` (HNSW) y Full-Text Search (`tsvector` + GIN) fusionados con *Reciprocal Rank Fusion* (RRF) en SQL nativo.
* **Recuperación en dos etapas (*Two-Stage Retrieval*):** Un *cross-encoder* ligero en CPU reordena los candidatos de RRF antes de enviar contexto al LLM.
* **Evaluación continua:** Uso de datasets etiquetados para medir `Recall@K`, `MRR@K`, latencia y **casos no respondibles** (tasa de rechazo correcto cuando la respuesta no existe en el corpus).

---

## 3. Análisis técnico: RAG Híbrido vs. Ventanas de Contexto Largas
Aunque los modelos comerciales actuales ofrecen ventanas de 100K a 1M+ tokens, la evidencia técnica demuestra que inyectar documentos completos en cada consulta no sustituye a un pipeline RAG:

| Dimensión | Ventana Larga (Contexto Completo) | Pipeline RAG Híbrido (DocuRAG) |
| :--- | :--- | :--- |
| **Precisión en documentos largos** | Degradación por efecto *Lost in the Middle* (caída de precisión en la zona media del contexto) | Alta precisión puntual al entregar únicamente los $K$ fragmentos más relevantes |
| **Complejidad y latencia** | Atención cuadrática $O(n^2)$ respecto al número de tokens; respuestas lentas (decenas de segundos) | Contexto pequeño y constante ($n$ acotado); recuperación en milisegundos/pocos segundos |
| **Costo operativo** | Alto costo recurrente por reenviar el corpus en cada pregunta | Reducción drástica de tokens enviados (~90%+ menos consumo por consulta) |
| **Trazabilidad y privacidad** | Difícil auditar qué fragmento exacto sustentó la respuesta; exposición total del corpus en nube | Cita obligatoria por archivo y página; índice y filtrado ejecutados localmente |

---

## 4. Conclusión de viabilidad
Un enfoque basado solo en pagar por mayor ventana de contexto resuelve demos puntuales, pero no sustituye una solución de ingeniería auditable, económica y reproducible. DocuRAG ya cubre la base arquitectónica correcta; el siguiente paso crítico para consolidarlo como tesis es **definir un corpus real con preguntas verificables** y registrar evidencia experimental automatizada (tablas y gráficas).
