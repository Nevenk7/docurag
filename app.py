from pathlib import Path
import streamlit as st
from src.db.database import get_connection
from src.ingest.pipeline import ingest_pdf
from src.rag.query import query_archive

st.set_page_config(page_title="DocuRAG — Archivo Inteligente", page_icon="📄", layout="wide")

RAW_DIR = Path("data/raw")
RAW_DIR.mkdir(parents=True, exist_ok=True)

def get_indexed_documents() -> list[tuple]:
    with get_connection() as conn:
        with conn.cursor() as cur:
            cur.execute(
                "SELECT filename, total_pages, created_at FROM documents ORDER BY created_at DESC;"
            )
            return cur.fetchall()

# --- Barra lateral: Ingesta y documentos indexados ---
with st.sidebar:
    st.header("📂 Gestión de Archivo")

    uploaded_files = st.file_uploader(
        "Sube uno o varios PDFs",
        type=["pdf"],
        accept_multiple_files=True,
    )

    if uploaded_files and st.button("Procesar e Indexar", type="primary", use_container_width=True):
        for uploaded in uploaded_files:
            dest_path = RAW_DIR / uploaded.name
            dest_path.write_bytes(uploaded.getbuffer())
            with st.spinner(f"Procesando {uploaded.name} (OCR + Embeddings)..."):
                ingest_pdf(dest_path)
        st.success("Ingesta finalizada.")
        st.rerun()

    st.divider()
    st.subheader("Documentos en PostgreSQL")
    docs = get_indexed_documents()
    if not docs:
        st.caption("Aún no hay documentos indexados.")
    else:
        for filename, pages, _ in docs:
            st.markdown(f"- **{filename}** ({pages} págs.)")

# --- Área principal: Chat RAG con citas ---
st.title("📄 DocuRAG")
st.caption("Búsqueda semántica local-first sobre archivos digitalizados con citas verificables.")

if "messages" not in st.session_state:
    st.session_state.messages = []

for msg in st.session_state.messages:
    with st.chat_message(msg["role"]):
        st.markdown(msg["content"])
        if msg.get("sources"):
            with st.expander("Ver fragmentos recuperados (Top-K)"):
                for src in msg["sources"]:
                    st.markdown(
                        f"**{src['filename']} — Pág. {src['page_number']}** "
                        f"| Modo: `{src.get('match_type', 'semántico')}` "
                        f"| RRF: `{src.get('rrf_score', 0):.4f}` "
                        f"| Similitud: `{src['similarity']:.3f}`"
                    )
                    
if prompt := st.chat_input("Haz una pregunta sobre tus documentos..."):
    st.session_state.messages.append({"role": "user", "content": prompt})
    with st.chat_message("user"):
        st.markdown(prompt)

    with st.chat_message("assistant"):
        with st.spinner("Buscando en pgvector y generando respuesta..."):
            result = query_archive(prompt, top_k=4)
        st.markdown(result["answer"])
        if result["sources"]:
            with st.expander("Ver fragmentos recuperados (Top-K)"):
                for src in result["sources"]:
                    st.markdown(
                        f"**{src['filename']} — Pág. {src['page_number']}** "
                        f"(Similitud: `{src['similarity']:.3f}`)"
                    )
                    st.caption(src["content"])

    st.session_state.messages.append(
        {"role": "assistant", "content": result["answer"], "sources": result["sources"]}
    )
