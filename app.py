from pathlib import Path
import streamlit as st
from src.db.database import get_connection
from src.ingest.pipeline import ingest_pdf
from src.rag.query import query_archive

st.set_page_config(
    page_title="DocuRAG",
    page_icon="▪",
    layout="wide",
    initial_sidebar_state="expanded",
)

# --- Estética Antigravity / Obsidian Minimal ---
st.markdown(
    """
    <style>
        @import url('https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600&family=JetBrains+Mono:wght@400;500&display=swap');

        :root {
            --bg-void: #060709;
            --bg-sidebar: #0A0C10;
            --bg-surface: #0F1218;
            --border-hairline: #1A1E27;
            --text-primary: #E6EDF3;
            --text-muted: #7D8590;
            --accent: #818CF8;
        }

        html, body, [class*="css"] {
            font-family: 'Inter', -apple-system, BlinkMacSystemFont, sans-serif;
            font-size: 13.5px;
            color: var(--text-primary);
        }

        /* Oculta Deploy, menú de opciones y footer, manteniendo el botón de abrir sidebar */
                [data-testid="stAppDeployButton"],
                [data-testid="stMainMenu"],
                [data-testid="stDecoration"],
                #MainMenu,
                footer {
                    display: none !important;
                }

        header[data-testid="stHeader"] {
            background: transparent !important;
            height: 2.2rem !important;
        }

        /* Contenedor principal más compacto y centrado */
        .block-container {
            padding-top: 1.5rem !important;
            padding-bottom: 5rem !important;
            max-width: 820px !important;
        }

        /* Sidebar profundo con borde de 1px */
        section[data-testid="stSidebar"] {
            background-color: var(--bg-sidebar) !important;
            border-right: 1px solid var(--border-hairline) !important;
            width: 270px !important;
        }

        section[data-testid="stSidebar"] .block-container {
            padding-top: 1.25rem !important;
        }

        /* Reemplaza el verde por defecto de <code> por badges sobrios */
        code {
            font-family: 'JetBrains Mono', monospace !important;
            font-size: 11px !important;
            background-color: #12161F !important;
            color: #9BA7B4 !important;
            border: 1px solid #1E2430 !important;
            padding: 1px 6px !important;
            border-radius: 4px !important;
        }

        /* Divisores casi invisibles */
        hr {
            border-color: var(--border-hairline) !important;
            margin: 0.9rem 0 !important;
        }

        /* Etiquetas de sección tipo IDE */
        .section-label {
            font-family: 'JetBrains Mono', monospace;
            font-size: 10.5px;
            letter-spacing: 0.08em;
            text-transform: uppercase;
            color: var(--text-muted);
            margin-bottom: 0.45rem;
        }

        .brand-title {
            font-size: 15px;
            font-weight: 600;
            letter-spacing: -0.02em;
            color: var(--text-primary);
            margin-bottom: 2px;
        }

        .brand-sub {
            font-size: 11.5px;
            color: var(--text-muted);
        }

        .hero-box {
            margin-top: 12vh;
            margin-bottom: 2rem;
        }

        .hero-title {
            font-size: 22px;
            font-weight: 600;
            letter-spacing: -0.03em;
            color: var(--text-primary);
            margin-bottom: 6px;
        }

        .hero-desc {
            font-size: 13px;
            color: var(--text-muted);
            line-height: 1.5;
        }

        /* Inputs, selectores y botones más finos */
        .stSelectbox > div > div,
        [data-testid="stFileUploaderDropzone"] {
            background-color: var(--bg-surface) !important;
            border: 1px solid var(--border-hairline) !important;
            border-radius: 6px !important;
            font-size: 12.5px !important;
        }

        .stButton > button {
            background-color: var(--bg-surface) !important;
            border: 1px solid var(--border-hairline) !important;
            color: var(--text-primary) !important;
            font-size: 12px !important;
            font-weight: 500 !important;
            border-radius: 6px !important;
            padding: 0.35rem 0.7rem !important;
            transition: border-color 0.15s ease, background-color 0.15s ease;
        }

        .stButton > button:hover {
            border-color: #2E3545 !important;
            background-color: #151922 !important;
        }

        /* Chat input flotante oscuro */
        [data-testid="stChatInput"] textarea {
            font-size: 13px !important;
        }

        [data-testid="stChatInput"] > div {
            background-color: var(--bg-surface) !important;
            border: 1px solid var(--border-hairline) !important;
            border-radius: 8px !important;
        }

        [data-testid="stChatInput"] > div:focus-within {
            border-color: #3B4254 !important;
        }

        /* Mensajes de chat compactos */
        [data-testid="stChatMessage"] {
            background-color: transparent !important;
            border-bottom: 1px solid #11141B;
            padding: 0.9rem 0.2rem !important;
            font-size: 13.5px !important;
        }

        /* Expander de fuentes discreto */
        [data-testid="stExpander"] {
            background-color: var(--bg-surface) !important;
            border: 1px solid var(--border-hairline) !important;
            border-radius: 6px !important;
            margin-top: 0.5rem;
        }

        [data-testid="stExpander"] summary {
            font-size: 12px !important;
            color: var(--text-muted) !important;
        }
    </style>
    """,
    unsafe_allow_html=True,
)

RAW_DIR = Path("data/raw")
RAW_DIR.mkdir(parents=True, exist_ok=True)

def get_indexed_documents() -> list[tuple]:
    with get_connection() as conn:
        with conn.cursor() as cur:
            cur.execute(
                "SELECT id, filename, total_pages FROM documents ORDER BY created_at DESC;"
            )
            return cur.fetchall()

def delete_document(doc_id: int, filename: str) -> None:
    with get_connection() as conn:
        with conn.cursor() as cur:
            cur.execute("DELETE FROM documents WHERE id = %s;", (doc_id,))
        conn.commit()
    local_file = RAW_DIR / filename
    if local_file.exists():
        local_file.unlink()

# --- Estado ---
if "messages" not in st.session_state:
    st.session_state.messages = []

docs = get_indexed_documents()

# --- Barra lateral ---
with st.sidebar:
    st.markdown(
        """
        <div class="brand-title">DocuRAG</div>
        <div class="brand-sub">local-first · <code>pgvector</code> + <code>FTS</code></div>
        """,
        unsafe_allow_html=True,
    )

    st.divider()
    st.markdown('<div class="section-label">Alcance</div>', unsafe_allow_html=True)

    doc_options = {"Todos los documentos": None}
    for doc_id, filename, _ in docs:
        doc_options[filename] = doc_id

    selected_label = st.selectbox(
        "Alcance de búsqueda",
        options=list(doc_options.keys()),
        label_visibility="collapsed",
    )
    selected_doc_id = doc_options[selected_label]

    st.divider()
    st.markdown('<div class="section-label">Ingesta PDF</div>', unsafe_allow_html=True)

    uploaded_files = st.file_uploader(
        "Subir PDF",
        type=["pdf"],
        accept_multiple_files=True,
        label_visibility="collapsed",
    )

    if uploaded_files and st.button("Procesar e indexar", use_container_width=True):
        for uploaded in uploaded_files:
            dest_path = RAW_DIR / uploaded.name
            dest_path.write_bytes(uploaded.getbuffer())
            with st.spinner(f"Indexando {uploaded.name}..."):
                ingest_pdf(dest_path)
        st.rerun()

    st.divider()
    st.markdown(
        f'<div class="section-label">Indexados ({len(docs)})</div>',
        unsafe_allow_html=True,
    )

    if not docs:
        st.caption("Sin documentos.")
    else:
        for doc_id, filename, pages in docs:
            col1, col2 = st.columns([0.82, 0.18], vertical_alignment="center")
            with col1:
                st.markdown(
                    f"<div style='font-size:12px; font-weight:500; line-height:1.3;'>{filename}</div>"
                    f"<div style='margin-top:2px;'><code>{pages} págs</code></div>",
                    unsafe_allow_html=True,
                )
            with col2:
                if st.button("×", key=f"del_{doc_id}", help=f"Eliminar {filename}"):
                    delete_document(doc_id, filename)
                    st.rerun()

    st.divider()
    if st.button("Nueva conversación", use_container_width=True):
        st.session_state.messages = []
        st.rerun()

# --- Área principal ---
def run_query(user_prompt: str) -> None:
    st.session_state.messages.append({"role": "user", "content": user_prompt})
    with st.chat_message("user"):
        st.markdown(user_prompt)

    with st.chat_message("assistant"):
        with st.spinner("Consultando índice híbrido..."):
            result = query_archive(user_prompt, top_k=4, document_id=selected_doc_id)
        st.markdown(result["answer"])
        if result["sources"]:
            with st.expander(f"Fuentes recuperadas ({len(result['sources'])})"):
                for src in result["sources"]:
                    st.markdown(
                        f"**{src['filename']}** · Pág. {src['page_number']} "
                        f"`{src.get('match_type', 'semántico')}` "
                        f"`RRF {src.get('rrf_score', 0):.4f}` "
                        f"`Sim {src['similarity']:.3f}`"
                    )
                    st.caption(src["content"])

    st.session_state.messages.append(
        {"role": "assistant", "content": result["answer"], "sources": result["sources"]}
    )

if not st.session_state.messages:
    st.markdown(
        f"""
        <div class="hero-box">
            <div class="section-label">Motor Híbrido · RRF k=60</div>
            <div class="hero-title">Consulta tu archivo documental</div>
            <div class="hero-desc">
                Búsqueda semántica y léxica exacta sobre documentos digitalizados con citas verificables.<br>
                Alcance activo: <code>{selected_label}</code>
            </div>
        </div>
        """,
        unsafe_allow_html=True,
    )
else:
    for msg in st.session_state.messages:
        with st.chat_message(msg["role"]):
            st.markdown(msg["content"])
            if msg.get("sources"):
                with st.expander(f"Fuentes recuperadas ({len(msg['sources'])})"):
                    for src in msg["sources"]:
                        st.markdown(
                            f"**{src['filename']}** · Pág. {src['page_number']} "
                            f"`{src.get('match_type', 'semántico')}` "
                            f"`RRF {src.get('rrf_score', 0):.4f}` "
                            f"`Sim {src['similarity']:.3f}`"
                        )
                        st.caption(src["content"])

if prompt := st.chat_input("Pregunta sobre folios, fechas, montos o contenido..."):
    run_query(prompt)
