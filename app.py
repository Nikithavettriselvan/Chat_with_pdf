# Streamlit Cloud has an old SQLite that ChromaDB can't use.
# These lines swap in a newer one there. On Mac and Windows they do nothing.
try:
    __import__("pysqlite3")
    import sys
    sys.modules["sqlite3"] = sys.modules.pop("pysqlite3")
except ImportError:
    pass

import hashlib
import html
import io
import streamlit as st
from pypdf import PdfReader
import chromadb
from groq import Groq

st.set_page_config(page_title="Chat with your PDF", page_icon="📄", layout="centered")

# ---------- Look and feel (Inter, tight letter spacing, soft cards) ----------
st.markdown("""
<style>
@import url('https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700&display=swap');

.stApp { background: #FAFAFA; }
.stApp, .stApp p, .stApp label, .stApp input, .stApp textarea, .stApp button, .stApp li {
    font-family: 'Inter', sans-serif !important;
    letter-spacing: -0.011em;
    color: #111111;
}
.stMarkdown, .hero, .stats, .stat, .section-label, .q, .a, .src, .chunk, .empty, .foot, .pill {
    font-family: 'Inter', sans-serif !important;
}
header[data-testid="stHeader"] { background: transparent; }
#MainMenu, footer, [data-testid="stToolbar"], [data-testid="stDecoration"] { display: none !important; }
.block-container { max-width: 760px; padding-top: 3.5rem; padding-bottom: 7rem; }

.hero { text-align: center; margin-bottom: 1.75rem; }
.pill {
    display: inline-block; font-size: 12px; font-weight: 600; letter-spacing: 0.02em;
    color: #404040; background: #EFEFEF; border: 1px solid #D9D9D9;
    padding: 5px 12px; border-radius: 999px; margin-bottom: 18px;
}
.hero h1 {
    font-family: 'Inter', sans-serif; font-size: 44px; font-weight: 700;
    letter-spacing: -0.035em; line-height: 1.08; color: #111111; margin: 0 0 12px; padding: 0;
}
.hero p { font-size: 16.5px; line-height: 1.55; color: #666666; margin: 0 auto; max-width: 520px; }

.stats { display: grid; grid-template-columns: repeat(4, 1fr); gap: 10px; margin: 6px 0 22px; }
.stat {
    background: #FFFFFF; border: 1px solid #E5E5E5; border-radius: 14px; padding: 14px 16px;
    box-shadow: 0 1px 2px rgba(0, 0, 0, 0.04);
}
.stat .v { font-size: 22px; font-weight: 700; letter-spacing: -0.03em; color: #111111; line-height: 1.1; }
.stat .l { font-size: 12.5px; color: #737373; margin-top: 4px; }

.section-label {
    font-size: 12px; font-weight: 600; letter-spacing: 0.06em; text-transform: uppercase;
    color: #737373; margin: 26px 0 10px;
}

.q-wrap { display: flex; justify-content: flex-end; margin: 22px 0 10px; }
.q {
    background: #111111; color: #FFFFFF; padding: 12px 18px; border-radius: 18px 18px 4px 18px;
    font-size: 15.5px; line-height: 1.5; max-width: 80%; letter-spacing: -0.011em;
}
.a {
    background: #FFFFFF; border: 1px solid #E5E5E5; border-radius: 18px; padding: 18px 20px;
    box-shadow: 0 4px 16px rgba(0, 0, 0, 0.06);
}
.a .tag { font-size: 12px; font-weight: 600; letter-spacing: 0.02em; color: #404040; margin-bottom: 6px; }
.a .txt { font-size: 16px; line-height: 1.6; color: #111111; }
.a.miss { background: #F5F5F5; border-color: #C8C8C8; border-style: dashed; }
.a.miss .tag { color: #525252; }
.a.err { background: #FFFFFF; border-color: #111111; }
.a.err .tag { color: #111111; }

.src {
    background: #FFFFFF; border: 1px solid #E5E5E5; border-radius: 12px; padding: 12px 14px; margin-bottom: 8px;
}
.src .top { display: flex; justify-content: space-between; align-items: center; margin-bottom: 8px; }
.src .badge {
    font-size: 11.5px; font-weight: 600; color: #404040; background: #EFEFEF;
    padding: 3px 9px; border-radius: 999px; letter-spacing: 0.01em;
}
.src .badge.off { color: #737373; background: #F0F0F0; }
.src .score { font-size: 12.5px; color: #737373; font-variant-numeric: tabular-nums; }
.src .bar { height: 5px; background: #F0F0F0; border-radius: 999px; overflow: hidden; margin-bottom: 10px; }
.src .bar span { display: block; height: 100%; background: linear-gradient(90deg, #555555, #111111); border-radius: 999px; }
.src .bar.off span { background: #C8C8C8; }
.src .body { font-size: 14px; line-height: 1.55; color: #404040; }

.chunk { background: #FFFFFF; border: 1px solid #E5E5E5; border-radius: 12px; padding: 12px 14px; margin-bottom: 8px; }
.chunk .n { font-size: 11.5px; font-weight: 600; color: #737373; letter-spacing: 0.04em; text-transform: uppercase; margin-bottom: 4px; }
.chunk .body { font-size: 14px; line-height: 1.55; color: #404040; }

.empty {
    text-align: center; color: #737373; font-size: 14.5px; padding: 26px 18px 8px;
    border: 1px dashed #D4D4D4; border-radius: 16px; background: #FFFFFF; margin-top: 8px;
}
@media (max-width: 640px) {
    .stats { grid-template-columns: repeat(2, 1fr); }
    .hero h1 { font-size: 34px; }
}
.foot { text-align: center; font-size: 12.5px; color: #A3A3A3; margin-top: 40px; letter-spacing: -0.005em; }

div[data-testid="stExpander"] details {
    background: #FFFFFF; border: 1px solid #E5E5E5 !important; border-radius: 14px !important;
}
div[data-testid="stExpander"] summary p { font-size: 14px; font-weight: 500; color: #404040; }

.stButton, .stButton button, [data-testid="stElementContainer"]:has(.stButton) { width: 100% !important; }
.stButton > button { background: #FFFFFF; border: 1px solid #E5E5E5; border-radius: 12px;
    padding: 10px 14px; font-size: 14px; font-weight: 500; color: #111111;
    box-shadow: 0 1px 2px rgba(0, 0, 0, 0.04); transition: all .15s ease;
}
.stButton > button:hover { border-color: #111111; color: #404040; background: #F5F5F5; }

[data-testid="stBottom"] > div, [data-testid="stBottomBlockContainer"] { background: #FAFAFA; }
[data-testid="stChatInput"] > div {
    background: #FFFFFF !important; border: 1px solid #E0E0E0 !important; border-radius: 16px !important;
    box-shadow: 0 6px 24px rgba(0, 0, 0, 0.08) !important;
}
[data-testid="stChatInput"] > div:focus-within {
    border-color: #111111 !important; box-shadow: 0 0 0 4px rgba(0, 0, 0, 0.08) !important;
}
[data-testid="stChatInput"] textarea { font-size: 15.5px; letter-spacing: -0.011em; }

[data-testid="stFileUploaderDropzone"] {
    background: #FFFFFF; border: 1.5px dashed #CFCFCF; border-radius: 16px; padding: 22px;
}
[data-testid="stFileUploaderDropzone"]:hover { border-color: #111111; background: #F5F5F5; }
[data-testid="stFileUploaderDropzoneInstructions"] span, [data-testid="stFileUploaderDropzoneInstructions"] small {
    font-family: 'Inter', sans-serif !important; letter-spacing: -0.011em;
}
[data-testid="stFileUploader"] label p { font-size: 14px; font-weight: 600; color: #111111; }
.file-chip {
    display: inline-flex; align-items: center; gap: 8px; font-size: 13.5px; font-weight: 500; color: #404040;
    background: #EFEFEF; border: 1px solid #D9D9D9; padding: 6px 12px; border-radius: 999px; margin: 4px 0 14px;
}
.warn-card {
    background: #F5F5F5; border: 1px solid #D4D4D4; color: #404040; border-radius: 14px; padding: 14px 16px; font-size: 14.5px;
}
</style>
""", unsafe_allow_html=True)


# ---------- Steps 3, 4, 5: read, cut, store (done once per PDF, then cached) ----------
@st.cache_resource(show_spinner=False)
def prepare(pdf_bytes, file_id):
    # STEP 3: READ the PDF
    reader = PdfReader(io.BytesIO(pdf_bytes))
    text = ""
    for page in reader.pages:
        text += page.extract_text() or ""

    # STEP 4: CUT into chunks
    # Short text (like story.pdf): 100 characters, 20 overlap. Real PDFs: 1000 characters, 200 overlap.
    size, step = (100, 80) if len(text) < 3000 else (1000, 800)
    chunks = []
    for i in range(0, len(text), step):
        chunks.append(text[i:i + size])

    # STEP 5: STORE (ChromaDB turns each chunk into embeddings here)
    # Every PDF gets its own collection, so chunks from different PDFs never mix.
    client = chromadb.Client()
    collection = client.get_or_create_collection(f"notes_{file_id}")
    if chunks:
        collection.upsert(
            documents=chunks,
            ids=[str(i) for i in range(len(chunks))]
        )
    return len(reader.pages), len(text), chunks, collection


# ---------- Steps 6 and 7: search, then ask ----------
def ask(question, collection):
    # STEP 6: SEARCH (find the closest chunks, no AI yet)
    results = collection.query(query_texts=[question], n_results=min(3, collection.count()))
    found = list(zip(results["documents"][0], results["distances"][0]))
    picked = [doc for doc, dist in found[:2]]

    # STEP 7: ASK (send only the picked chunks + question to the LLM)
    notes = "\n\n".join(picked)
    prompt = f"""Answer ONLY using these notes.
If the answer is not in the notes, say "Not in your notes."

Notes:
{notes}

Question: {question}"""
    try:
        ai = Groq(api_key=st.secrets["GROQ_API_KEY"])
        response = ai.chat.completions.create(
            model="openai/gpt-oss-20b",
            messages=[{"role": "user", "content": prompt}]
        )
        answer, error = response.choices[0].message.content, False
    except Exception:
        answer, error = "Couldn't reach the AI. Check that GROQ_API_KEY is saved in your app’s Secrets on Streamlit.", True
    return {"question": question, "answer": answer, "error": error, "found": found}


def match_percent(distance):
    # ChromaDB's default distance for these embeddings: 0 = same meaning, 2 = opposite
    return max(0, min(100, round((1 - distance / 2) * 100)))


def clean(text):
    return html.escape(text.replace("\n", " ").strip())


# ---------- Page ----------
st.markdown("""
<div class="hero">
  <div class="pill">RAG · Chat with your documents</div>
  <h1>Chat with your PDF</h1>
  <p>Upload a PDF and ask as many questions as you like. Answers come only from your document. If it isn’t there, the app says so.</p>
</div>
""", unsafe_allow_html=True)

uploaded = st.file_uploader("Upload your PDF", type="pdf")

if "messages" not in st.session_state:
    st.session_state.messages = []

if uploaded is None:
    st.session_state.messages = []
    st.session_state.file_id = None
    st.markdown('<div class="empty">Upload a PDF above to get started. College notes, a company policy, a story: anything with real text.</div>',
                unsafe_allow_html=True)
    st.chat_input("Upload a PDF first…", disabled=True)
    st.markdown('<div class="foot">Read → Cut → Store → Search → Ask · Built by Nikitha V</div>',
                unsafe_allow_html=True)
    st.stop()

pdf_bytes = uploaded.getvalue()
file_id = hashlib.md5(pdf_bytes).hexdigest()[:16]
if st.session_state.get("file_id") != file_id:
    st.session_state.file_id = file_id
    st.session_state.messages = []  # new PDF, fresh chat

with st.spinner("Reading, cutting and storing your PDF…"):
    pages, characters, chunks, collection = prepare(pdf_bytes, file_id)

st.markdown(f"""
<div class="stats">
  <div class="stat"><div class="v">{pages}</div><div class="l">Pages read</div></div>
  <div class="stat"><div class="v">{characters:,}</div><div class="l">Characters</div></div>
  <div class="stat"><div class="v">{len(chunks)}</div><div class="l">Chunks</div></div>
  <div class="stat"><div class="v">{collection.count()}</div><div class="l">Stored</div></div>
</div>
""", unsafe_allow_html=True)

if characters == 0:
    st.markdown('<div class="warn-card"><b>No text found in this PDF.</b> It is probably a scanned image. Try a PDF with real, selectable text.</div>',
                unsafe_allow_html=True)
    st.chat_input("This PDF has no text…", disabled=True)
    st.stop()

with st.expander("How your PDF was prepared"):
    for n, c in enumerate(chunks[:50]):
        st.markdown(f'<div class="chunk"><div class="n">Chunk {n}</div><div class="body">{clean(c)}</div></div>',
                    unsafe_allow_html=True)
    if len(chunks) > 50:
        st.caption(f"Showing the first 50 of {len(chunks)} chunks.")

if not st.session_state.messages:
    st.markdown('<div class="empty">Ask your first question below. Keep asking: every answer shows the exact parts of the PDF it came from.</div>',
                unsafe_allow_html=True)
else:
    st.markdown('<div class="section-label">Conversation</div>', unsafe_allow_html=True)

for m in st.session_state.messages:
    st.markdown(f'<div class="q-wrap"><div class="q">{clean(m["question"])}</div></div>', unsafe_allow_html=True)
    if m["error"]:
        kind, tag = "a err", "Something went wrong"
    elif "not in your notes" in m["answer"].lower():
        kind, tag = "a miss", "Not found in your PDF"
    else:
        kind, tag = "a", "Answer · from your PDF"
    st.markdown(f'<div class="{kind}"><div class="tag">{tag}</div><div class="txt">{clean(m["answer"])}</div></div>',
                unsafe_allow_html=True)
    used_count = min(2, len(m["found"]))
    with st.expander(f"Sources · {used_count} chunk{'s' if used_count != 1 else ''} used"):
        for rank, (doc, dist) in enumerate(m["found"]):
            used = rank < 2
            label = ["Best match", "2nd match", "Not used"][min(rank, 2)]
            pct = match_percent(dist)
            st.markdown(f"""
<div class="src">
  <div class="top"><span class="badge{'' if used else ' off'}">{label}</span>
  <span class="score">{pct}% match · distance {dist:.3f}</span></div>
  <div class="bar{'' if used else ' off'}"><span style="width:{pct}%"></span></div>
  <div class="body">{clean(doc)}</div>
</div>""", unsafe_allow_html=True)

if st.session_state.messages:
    left, right = st.columns([3, 1])
    if right.button("Clear chat"):
        st.session_state.messages = []
        st.rerun()

question = st.chat_input("Ask a question about your PDF…")
if question:
    with st.spinner("Reading your notes…"):
        st.session_state.messages.append(ask(question, collection))
    st.rerun()

st.markdown('<div class="foot">Read → Cut → Store → Search → Ask · Built by Nikitha V</div>',
            unsafe_allow_html=True)
