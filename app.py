import streamlit as st
import sqlite3
from datetime import datetime
from PyPDF2 import PdfReader
import google.generativeai as genai
from dotenv import load_dotenv
import os

# ---------------- CONFIG ----------------
load_dotenv()
genai.configure(api_key=os.getenv("GEMINI_API_KEY", ""))
MODEL = "models/gemini-2.0-flash-lite"

# ---------------- DATABASE ----------------
DB_FILE = "history.db"
conn = sqlite3.connect(DB_FILE, check_same_thread=False)
c = conn.cursor()
c.execute("""
CREATE TABLE IF NOT EXISTS history (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    created_at TEXT,
    input_text_snippet TEXT,
    platform TEXT,
    tone TEXT,
    linkedin_output TEXT,
    instagram_output TEXT,
    youtube_output TEXT
)
""")
conn.commit()

# ---------------- UTILITIES ----------------
def extract_text_from_pdf(uploaded_file):
    text = ""
    try:
        reader = PdfReader(uploaded_file)
        for page in reader.pages:
            text += page.extract_text() or ""
    except Exception:
        text = ""
    return text.strip()

def generate_with_gemini(prompt: str):
    try:
        model = genai.GenerativeModel(MODEL)
        resp = model.generate_content(prompt)
        return resp.text if resp else ""
    except Exception as e:
        return f"❌ Gemini error: {e}"

def save_to_history(input_text, platform, tone, linkedin, instagram, youtube):
    snippet = (input_text or "")[:250]
    c.execute("""
        INSERT INTO history (created_at, input_text_snippet, platform, tone, linkedin_output, instagram_output, youtube_output)
        VALUES (?, ?, ?, ?, ?, ?, ?)
    """, (datetime.now().strftime("%Y-%m-%d %H:%M:%S"), snippet, platform, tone, linkedin, instagram, youtube))
    conn.commit()

def fetch_history():
    rows = c.execute("""
        SELECT created_at, input_text_snippet, platform, tone, linkedin_output, instagram_output, youtube_output
        FROM history ORDER BY id DESC
    """).fetchall()
    data = []
    for r in rows:
        data.append({
            "created_at": r[0],
            "input_text_snippet": r[1],
            "platform": r[2],
            "tone": r[3],
            "linkedin_output": r[4],
            "instagram_output": r[5],
            "youtube_output": r[6],
        })
    return data

# ---------------- UI / LAYOUT ----------------
st.set_page_config(page_title="CONTENT REPURPOSING", layout="wide", page_icon="✨")

st.markdown("""
<style>
@import url('https://fonts.googleapis.com/css2?family=Inter:wght@400;600;700&display=swap');
body, .stApp { background-color: #f5f5f5; font-family: 'Inter', sans-serif; color: #111827; }
.header { text-align: center; margin-bottom: 25px; }
.title { font-size: 36px; font-weight: 700; color: #111827; margin-bottom: 5px; }
.subtitle { color: #4b5563; font-size: 16px; margin-bottom: 20px; }
.card { background: #ffffff; padding: 25px; border-radius: 12px; box-shadow: 0 4px 15px rgba(0,0,0,0.08); margin-bottom: 20px; }
.output-box { background:#ffffff; padding:20px; border-radius:12px; box-shadow: 0 2px 10px rgba(0,0,0,0.06); margin-top:10px; color: #111827; }
.stButton>button { background-color:#4b82f0; color:white; font-weight:600; border-radius:8px; padding:0.5rem 1rem; }
.stButton>button:hover { background-color:#3a64c6; color:white; }
.history-item { background:#ffffff; padding:20px; border-radius:12px; margin-bottom:20px; box-shadow: 0 2px 10px rgba(0,0,0,0.06); color: #111827; }
textarea, .stTextArea textarea { background-color: #f9fafb; color: #111827; border-radius:8px; padding:10px; }
</style>
<div class="header">
    <div class="title">CONTENT REPURPOSING</div>
    <div class="subtitle">Turn blogs, PDFs, or transcripts into LinkedIn, Instagram & YouTube content instantly.</div>
</div>
""", unsafe_allow_html=True)

tab1, tab2, tab3 = st.tabs(["Generate Content", "History", "Gemini Agent"])

# ------------------ GENERATION TAB ------------------
with tab1:
    st.markdown("<div class='card'>", unsafe_allow_html=True)
    col1, col2 = st.columns([3,1])
    with col1:
        uploaded_file = st.file_uploader("Upload a text or PDF file", type=["txt","pdf"])
        pasted = st.text_area("Or paste your blog/article/transcript here", height=300, placeholder="Paste here...", key="input_area")
    with col2:
        st.markdown("### Options")
        platform = st.selectbox("Target Platform", ["Multi-platform (LinkedIn + Instagram + YouTube)", "LinkedIn", "Instagram", "YouTube"])
        tone = st.selectbox("Tone", ["Formal", "Casual", "Promotional", "Informative"])
    st.markdown("</div>", unsafe_allow_html=True)

    input_text = pasted or ""
    if uploaded_file:
        name = uploaded_file.name.lower()
        if name.endswith(".txt"):
            input_text += uploaded_file.read().decode("utf-8", errors="ignore") + "\n\n"
        elif name.endswith(".pdf"):
            pdf_text = extract_text_from_pdf(uploaded_file)
            input_text += pdf_text + "\n\n"

    if st.button("Generate Content", use_container_width=True):
        if not input_text.strip():
            st.warning("Please provide text before generating.")
        else:
            with st.spinner("Generating content with Gemini..."):
                linkedin_out = instagram_out = youtube_out = ""
                if "LinkedIn" in platform or "Multi" in platform:
                    linkedin_out = generate_with_gemini(f"Write a LinkedIn post (~100 words) in {tone.lower()} tone:\n{input_text}")
                if "Instagram" in platform or "Multi" in platform:
                    instagram_out = generate_with_gemini(f"Write two short Instagram captions (~50 words each) in {tone.lower()} tone:\n{input_text}")
                if "YouTube" in platform or "Multi" in platform:
                    youtube_out = generate_with_gemini(f"Write a 30-second YouTube Shorts script in {tone.lower()} tone:\n{input_text}")

                save_to_history(input_text, platform, tone, linkedin_out, instagram_out, youtube_out)
                st.success("✅ Content generated successfully!")

                st.markdown("<div class='output-box'>", unsafe_allow_html=True)
                if linkedin_out:
                    st.text_area("LinkedIn Output", value=linkedin_out, height=300, key="ln_out")
                if instagram_out:
                    st.text_area("Instagram Output", value=instagram_out, height=300, key="insta_out")
                if youtube_out:
                    st.text_area("YouTube Output", value=youtube_out, height=300, key="yt_out")
                st.markdown("</div>", unsafe_allow_html=True)

# ------------------ HISTORY TAB ------------------
with tab2:
    st.subheader("📜 Your History")
    data = fetch_history()
    if not data:
        st.info("No history found yet.")
    else:
        for idx, rec in enumerate(data):
            st.markdown(
                f"<div class='history-item'><strong>Date:</strong> {rec['created_at']} | "
                f"<strong>Platform:</strong> {rec['platform']} | <strong>Tone:</strong> {rec['tone']}</div>",
                unsafe_allow_html=True
            )
            with st.expander("View Full Content", expanded=False):
                st.markdown(f"**Input Snippet:**\n{rec['input_text_snippet']}")
                col1, col2, col3 = st.columns(3)
                if rec.get("linkedin_output"):
                    with col1:
                        st.text_area(f"LinkedIn ({idx})", value=rec['linkedin_output'], height=300, key=f"hist_ln_{idx}")
                if rec.get("instagram_output"):
                    with col2:
                        st.text_area(f"Instagram ({idx})", value=rec['instagram_output'], height=300, key=f"hist_inst_{idx}")
                if rec.get("youtube_output"):
                    with col3:
                        st.text_area(f"YouTube ({idx})", value=rec['youtube_output'], height=300, key=f"hist_yt_{idx}")

# ------------------ GEMINI AGENT TAB ------------------
with tab3:
    st.subheader("💬 Gemini Agent")
    st.write("Chat directly with Gemini — summarize, explain, or brainstorm ideas.")

    if "chat_history" not in st.session_state:
        st.session_state.chat_history = []
    if "user_input" not in st.session_state:
        st.session_state.user_input = ""

    # Display chat
    for chat in st.session_state.chat_history:
        if chat["role"] == "user":
            st.markdown(f"🧑‍💻 **You:** {chat['text']}")
        else:
            st.markdown(f"🤖 **Gemini:** {chat['text']}")

    # Input box — clears after sending
    user_input = st.text_input("Type your message here...", value=st.session_state.user_input, key="chat_input")

    if st.button("Send", use_container_width=True):
        if not user_input.strip():
            st.warning("Please type a message.")
        else:
            with st.spinner("Gemini is thinking..."):
                response = generate_with_gemini(user_input)
                st.session_state.chat_history.append({"role": "user", "text": user_input})
                st.session_state.chat_history.append({"role": "assistant", "text": response})

                # ✅ Clear input for next message
                st.session_state.user_input = ""
                st.rerun()

st.markdown("---")
st.caption("Built with ❤️ Streamlit + Gemini | Professional & calm theme | Only readable PDFs & text supported")
