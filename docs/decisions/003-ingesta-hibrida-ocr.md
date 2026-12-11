# ADR-003: Estrategia híbrida de extracción (PyMuPDF nativo + OpenCV/RapidOCR)

* **Fecha:** 2026-12-11
* **Estado:** Aceptada

## Contexto
En archivos históricos y administrativos conviven PDFs generados digitalmente con documentos antiguos escaneados como imágenes (a menudo con ruido, sombras o papel amarillento). Aplicar OCR a todos los documentos desperdicia CPU y reduce precisión en PDFs digitales.

## Decisión
Implementar un extractor híbrido por página:
1. Se intenta lectura nativa con **PyMuPDF**. Si supera el umbral de 50 caracteres, se conserva directamente.
2. Si no supera el umbral, se renderiza a **250 DPI**, se aplica limpieza con **OpenCV** (escala de grises, reducción de ruido y binarización adaptativa) y se extrae el texto con **RapidOCR**.
3. Se calcula un **hash SHA-256** del archivo para garantizar idempotencia en la ingesta y evitar duplicados en PostgreSQL.
