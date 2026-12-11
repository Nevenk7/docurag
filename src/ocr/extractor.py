import cv2
import numpy as np
from rapidocr_onnxruntime import RapidOCR

# Inicializamos el motor una sola vez para no recargar los modelos ONNX en cada página
_ocr_engine = RapidOCR()

def preprocess_image(image_bytes: bytes) -> np.ndarray:
    """Limpia ruido de escaneo: convierte a escala de grises y mejora el contraste."""
    np_arr = np.frombuffer(image_bytes, np.uint8)
    img = cv2.imdecode(np_arr, cv2.IMREAD_COLOR)

    # 1. Escala de grises
    gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)

    # 2. Suavizado ligero para reducir manchas/ruido de papel viejo
    denoised = cv2.fastNlMeansDenoising(gray, h=10)

    # 3. Binarización adaptativa para resaltar texto sobre fondos amarillentos o con sombras
    thresh = cv2.adaptiveThreshold(
        denoised, 255, cv2.ADAPTIVE_THRESH_GAUSSIAN_C, cv2.THRESH_BINARY, 31, 11
    )
    return thresh

def extract_text_from_image(image_bytes: bytes) -> str:
    """Ejecuta preprocesamiento con OpenCV y extrae texto con RapidOCR."""
    cleaned_img = preprocess_image(image_bytes)
    result, _ = _ocr_engine(cleaned_img)

    if not result:
        return ""

    # RapidOCR devuelve una lista de [coordenadas, texto, confianza]
    lines = [item[1] for item in result if item[1].strip()]
    return "\n".join(lines)
