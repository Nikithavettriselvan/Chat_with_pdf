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

st.set_page_config(page_title="Ask your PDF", page_icon="📄", layout="wide", initial_sidebar_state="expanded")

# ---------- Look and feel (black, white, grey) ----------

st.markdown("""
<style>
@import url('https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700;800&family=IBM+Plex+Mono:wght@400;500;600&display=swap');

:root { --ink:#111111; --ink2:#404040; --mute:#737373; --line:#E2E2E2; --paper:#FFFFFF; --soft:#F4F4F4; }

.stApp { background: var(--paper); }
.stApp, .stApp p, .stApp label, .stApp input, .stApp textarea, .stApp button, .stApp li {
    font-family: 'Inter', sans-serif !important; letter-spacing: -0.01em; color: var(--ink);
}
header[data-testid="stHeader"] { background: transparent; }
#MainMenu, footer, [data-testid="stToolbar"], [data-testid="stDecoration"] { display: none !important; }
.block-container { max-width: 800px; padding-top: 3rem; padding-bottom: 8rem; }

/* ---- type helpers ---- */
.mono { font-family: 'IBM Plex Mono', monospace !important; font-size: 11px; font-weight: 500;
        letter-spacing: 0.08em; text-transform: uppercase; color: var(--mute); }
.head { border-bottom: 2px solid var(--ink); padding-bottom: 22px; margin-bottom: 28px; }
.head h1 { font-family: 'Inter', sans-serif !important; font-size: 56px; font-weight: 800;
           letter-spacing: -0.045em; line-height: 1; color: var(--ink); margin: 10px 0 14px; padding: 0; }
.head p { font-size: 15.5px; line-height: 1.6; color: var(--mute); margin: 0; max-width: 560px; }

/* ---- uploader ---- */
[data-testid="stFileUploaderDropzone"] { background: var(--soft); border: 1.5px dashed #BDBDBD; border-radius: 0; padding: 20px; }
[data-testid="stFileUploaderDropzone"]:hover { border-color: var(--ink); background: #EEEEEE; }
[data-testid="stFileUploader"] label p { font-family: 'IBM Plex Mono', monospace !important; font-size: 11px;
        font-weight: 500; letter-spacing: 0.08em; text-transform: uppercase; color: var(--mute); }
[data-testid="stFileUploaderDropzone"] button { border-radius: 0; border: 1px solid var(--ink); background: var(--ink); }
[data-testid="stFileUploaderDropzone"] button, [data-testid="stFileUploaderDropzone"] button * { color: #FFFFFF !important; }

/* ---- conversation ---- */
.turn { margin: 30px 0 0; }
.turn .who { margin-bottom: 8px; }
.q { font-size: 21px; font-weight: 600; letter-spacing: -0.025em; line-height: 1.35; color: var(--ink); }
.a { margin-top: 18px; padding: 16px 20px; background: var(--soft); border-left: 4px solid var(--ink); }
.a .txt { font-size: 16px; line-height: 1.65; color: var(--ink); }
.a.miss { background: var(--paper); border-left: 4px dashed #A3A3A3; border-top: 1px dashed #D0D0D0; border-bottom: 1px dashed #D0D0D0; border-right: 1px dashed #D0D0D0; }
.a.miss .txt { color: var(--ink2); }
.a.err { background: var(--paper); border: 2px solid var(--ink); }

.src { padding: 12px 0; border-bottom: 1px solid var(--line); }
.src .top { display: flex; justify-content: space-between; margin-bottom: 8px; }
.src .bar { height: 3px; background: var(--line); margin-bottom: 10px; }
.src .bar span { display: block; height: 100%; background: var(--ink); }
.src .bar.off span { background: #BDBDBD; }
.src .body { font-size: 13.5px; line-height: 1.6; color: var(--ink2); }
.chunk { padding: 10px 0; border-bottom: 1px solid var(--line); }
.chunk .body { font-size: 13.5px; line-height: 1.6; color: var(--ink2); margin-top: 4px; }

.empty { border: 1px solid var(--ink); padding: 34px 24px; text-align: center; margin-top: 10px; }
.empty b { font-size: 18px; letter-spacing: -0.02em; }
.empty p { color: var(--mute); font-size: 14.5px; margin: 8px 0 0; }
.warn-card { border: 2px solid var(--ink); padding: 16px 18px; font-size: 14.5px; }
.file-chip { display: inline-block; font-family: 'IBM Plex Mono', monospace !important; font-size: 12px;
             background: var(--ink); color: #FFF; padding: 5px 10px; margin: 14px 0 6px; }

div[data-testid="stExpander"] details { border: 1px solid var(--line) !important; border-radius: 0 !important; background: var(--paper); margin-top: 12px; }
div[data-testid="stExpander"] summary p { font-family: 'IBM Plex Mono', monospace !important; font-size: 12px; font-weight: 500;
             letter-spacing: 0.05em; text-transform: uppercase; color: var(--ink2); }

/* ---- chat input ---- */
[data-testid="stBottom"] > div, [data-testid="stBottomBlockContainer"] { background: var(--paper); }
[data-testid="stChatInput"] > div { background: var(--paper) !important; border: 2px solid var(--ink) !important; border-radius: 0 !important; box-shadow: none !important; }
[data-testid="stChatInput"] > div:focus-within { box-shadow: 4px 4px 0 var(--ink) !important; }
[data-testid="stChatInput"] textarea { font-size: 15.5px; }

/* ---- dark sidebar ---- */
[data-testid="stSidebar"] { background: var(--ink); border-right: none; }
[data-testid="stSidebar"] * { color: #EDEDED !important; }
[data-testid="stSidebar"] .mono { color: #8A8A8A !important; }
.side-brand { font-size: 22px; font-weight: 800; letter-spacing: -0.04em; margin: 4px 0 2px; }
.side-row { display: flex; justify-content: space-between; align-items: baseline; padding: 11px 0; border-bottom: 1px solid #2B2B2B; }
.side-row .k { font-size: 13.5px; color: #A8A8A8 !important; }
.side-row .v { font-family: 'IBM Plex Mono', monospace !important; font-size: 15px; font-weight: 600; }
.side-note { font-size: 12.5px; line-height: 1.6; color: #9A9A9A !important; margin-top: 18px; }
[data-testid="stSidebar"] .stButton > button { width: 100%; background: transparent; border: 1px solid #555; border-radius: 0; padding: 9px 14px; font-size: 13px; font-weight: 500; }
[data-testid="stSidebar"] .stButton > button:hover { background: #FFFFFF; border-color: #FFFFFF; }
[data-testid="stSidebar"] .stButton > button:hover * { color: #111111 !important; }

@media (max-width: 640px) { .head h1 { font-size: 38px; } .q { font-size: 18px; } }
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
def side_info(rows, note):
    body = "".join(f'<div class="side-row"><span class="k">{k}</span><span class="v">{v}</span></div>' for k, v in rows)
    st.sidebar.markdown(f'<div class="mono">Chat with</div><div class="side-brand">your PDF</div>'
                        f'<div style="margin-top:22px">{body}</div><div class="side-note">{note}</div>',
                        unsafe_allow_html=True)

st.markdown("""
<div class="head">
  <div class="mono">Read &nbsp;/&nbsp; Cut &nbsp;/&nbsp; Store &nbsp;/&nbsp; Search &nbsp;/&nbsp; Ask</div>
  <h1>Ask your PDF.</h1>
  <p>Upload a document and ask questions in plain English. Every answer comes only from your PDF, and the exact passages used are shown underneath.</p>
</div>
""", unsafe_allow_html=True)

uploaded = st.file_uploader("Step 1 · Upload a PDF", type="pdf")

if "messages" not in st.session_state:
    st.session_state.messages = []

if uploaded is None:
    st.session_state.messages = []
    st.session_state.file_id = None
    side_info([("Pages", "–"), ("Characters", "–"), ("Chunks", "–"), ("Stored", "–")],
              "No document loaded yet. Upload a PDF to begin.")
    st.markdown('<div class="empty"><b>No document yet.</b><p>Upload a PDF above. College notes, a policy, a story: anything with real, selectable text.</p></div>',
                unsafe_allow_html=True)
    st.chat_input("Upload a PDF first…", disabled=True)
    st.stop()

pdf_bytes = uploaded.getvalue()
file_id = hashlib.md5(pdf_bytes).hexdigest()[:16]

if st.session_state.get("file_id") != file_id:
    st.session_state.file_id = file_id
    st.session_state.messages = []  # new PDF, fresh chat

with st.spinner("Reading, cutting and storing your PDF…"):
    pages, characters, chunks, collection = prepare(pdf_bytes, file_id)

side_info([("Pages", pages), ("Characters", f"{characters:,}"), ("Chunks", len(chunks)), ("Stored", collection.count())],
          "Answers use only the 2 closest passages from your PDF. If the answer isn't there, the app says so.")
if st.session_state.messages:
    if st.sidebar.button("Clear chat"):
        st.session_state.messages = []
        st.rerun()

if characters == 0:
    st.markdown('<div class="warn-card"><b>No text found in this PDF.</b> It is probably a scanned image. Try a PDF with real, selectable text.</div>',
                unsafe_allow_html=True)
    st.chat_input("This PDF has no text…", disabled=True)
    st.stop()

with st.expander("How your PDF was prepared"):
    for n, c in enumerate(chunks[:50]):
        st.markdown(f'<div class="chunk"><div class="mono">Chunk {n:02d}</div><div class="body">{clean(c)}</div></div>',
                    unsafe_allow_html=True)
    if len(chunks) > 50:
        st.caption(f"Showing the first 50 of {len(chunks)} chunks.")

if not st.session_state.messages:
    st.markdown('<div class="empty"><b>Ready.</b><p>Type your first question in the box below.</p></div>',
                unsafe_allow_html=True)
else:
    for m in st.session_state.messages:
        if m["error"]:
            kind, tag = "a err", "Something went wrong"
        elif "not in your notes" in m["answer"].lower():
            kind, tag = "a miss", "Not in your PDF"
        else:
            kind, tag = "a", "Answer"
        st.markdown(f"""
        <div class="turn">
          <div class="mono who">You asked</div>
          <div class="q">{clean(m["question"])}</div>
          <div class="a-wrap"><div class="{kind}"><div class="mono" style="margin-bottom:6px">{tag}</div>
          <div class="txt">{clean(m["answer"])}</div></div></div>
        </div>""", unsafe_allow_html=True)

        used_count = min(2, len(m["found"]))
        with st.expander(f"Sources · {used_count} passage{'s' if used_count != 1 else ''} used"):
            for rank, (doc, dist) in enumerate(m["found"]):
                used = rank < 2
                label = ["01 · Best match", "02 · Second match", "03 · Not used"][min(rank, 2)]
                pct = match_percent(dist)
                st.markdown(f"""
                <div class="src">
                  <div class="top"><span class="mono" style="color:#111">{label}</span>
                  <span class="mono">{pct}% match · {dist:.3f}</span></div>
                  <div class="bar{'' if used else ' off'}"><span style="width:{pct}%"></span></div>
                  <div class="body">{clean(doc)}</div>
                </div>""", unsafe_allow_html=True)

question = st.chat_input("Ask a question about your PDF…")
if question:
    with st.spinner("Reading your PDF…"):
        st.session_state.messages.append(ask(question, collection))
    st.rerun()
