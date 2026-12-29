# 02 — Criterios y Selección del Dominio de Estudio

* **Fecha:** 2026-12-29
* **Estado:** En evaluación (previo a congelar el corpus final)

## Problema identificado
Durante la fase inicial de desarrollo se utilizaron 4 documentos de prueba heterogéneos. Esto permitió validar la arquitectura, las pruebas unitarias y el flujo de evaluación, pero resulta insuficiente para demostrar el rendimiento real de la búsqueda híbrida (`pgvector` + `FTS` + `RRF`) y del reranker (`FlashRank`), ya que el corpus no presenta ambigüedad ni densidad terminológica real.

---

## Criterios obligatorios para elegir el corpus de tesis
1. **Disponibilidad legal y ética:** Documentos 100% públicos, sin datos personales, expedientes confidenciales ni restricciones de derechos de uso.
2. **Capacidad de auditoría humana:** El investigador debe poder leer los fragmentos citados y verificar por cuenta propia si la respuesta es correcta o si existe alucinación, sin depender de otra IA externa para interpretar el texto.
3. **Estrés real para el motor híbrido:** El dominio debe combinar lenguaje natural (donde destaca `pgvector` y `FlashRank`) con claves, artículos, siglas o cifras exactas (donde destaca `FTS`).
4. **Relevancia práctica:** Resolver un problema concreto de búsqueda lenta y propensa a error humano.

---

## Comparativa de dominios candidatos

| Dominio candidato | Ventajas | Riesgos / Limitaciones | Veredicto preliminar |
| :--- | :--- | :--- | :--- |
| **1. Literatura científica (papers)** | Alta densidad técnica; buen escenario para medir control de alucinaciones. | Barrera alta de comprensión en áreas aún en estudio; dificulta auditar manualmente si el RAG alucina sin recurrir a otro LLM. | **Descartado como eje único** por riesgo de dependencia en la validación humana. |
| **2. Normas Oficiales Mexicanas (NOMs) / Guías técnicas** | 100% públicas; abundan códigos, siglas y referencias exactas ideales para FTS + vectorial. | Menor cercanía práctica inmediata si no se vincula a un flujo de trabajo concreto. | **Alternativa viable** si se acota a una familia específica de normas. |
| **3. Normativa pública administrativa y de pensiones + casos sintéticos** | Documentos 100% públicos (leyes, reglamentos, manuales de procedimientos, lineamientos en DOF). Permite simular casos reales de cálculo o requisitos sin tocar expedientes privados. Alta utilidad práctica y auditoría humana directa. | Requiere redactar cuidadosamente los casos sintéticos y un subconjunto de preguntas **no respondibles** para medir rechazo correcto. | **Candidato principal** por equilibrio entre impacto real, legalidad y auditabilidad. |

---

## Plan de cierre de corpus
1. Seleccionar entre **15 y 30 documentos reales** (PDF nativos y escaneados para poner a prueba también el módulo de OCR) pertenecientes al dominio elegido.
2. Construir `evals/dataset.json` con al menos **25–30 consultas** distribuidas en:
   * Léxicas / exactas (artículos, claves, siglas).
   * Semánticas / conceptuales (casos redactados en lenguaje cotidiano).
   * Híbridas / multi-documento.
   * Filtradas por colección (carpeta).
   * **No respondibles** (para cuantificar tasa de rechazo correcto y control de alucinaciones).
3. Automatizar el registro de corridas (`evals/history.json`) y la generación de gráficas comparativas en `docs/research/figures/`.
