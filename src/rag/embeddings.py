import os
from google import genai
from google.genai import types

_client = genai.Client(api_key=os.getenv("GEMINI_API_KEY"))

def get_embedding(text: str, task_type: str = "RETRIEVAL_DOCUMENT") -> list[float]:
    """
    Genera un vector de 768 dimensiones usando Gemini.
    task_type: 'RETRIEVAL_DOCUMENT' para guardar chunks, 'RETRIEVAL_QUERY' para preguntas.
    """
    response = _client.models.embed_content(
        model="gemini-embedding-001",
        contents=text,
        config=types.EmbedContentConfig(
            task_type=task_type,
            output_dimensionality=768,
        ),
    )
    return response.embeddings[0].values
