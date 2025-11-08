from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
import sqlite3
from datetime import datetime
import google.generativeai as genai
from dotenv import load_dotenv
import os
from PyPDF2 import PdfReader

# ---------------- CONFIG ----------------
load_dotenv()
genai.configure(api_key=os.getenv("GEMINI_API_KEY", ""))
MODEL = "models/gemini-2.0-flash"

app = FastAPI(title="CONTENT REPURPOSING BACKEND")

# Allow Streamlit frontend to call this API
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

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

# ---------------- MODELS ----------------
class GenerateRequest(BaseModel):
    input_text: str
    platform: str
    tone: str

class AgentRequest(BaseModel):
    task: str
    content: str

# ---------------- UTILITIES ----------------
def generate_with_gemini(prompt: str):
    model = genai.GenerativeModel(MODEL)
    resp = model.generate_content(prompt)
    return resp.text if resp else ""

# ---------------- ENDPOINTS ----------------
@app.post("/generate/")
def generate_content(req: GenerateRequest):
    linkedin_out = instagram_out = youtube_out = ""
    try:
        if req.platform == "LinkedIn" or req.platform.startswith("Multi"):
            linkedin_out = generate_with_gemini(f"Write a LinkedIn post (~100 words) in {req.tone.lower()} tone:\n{req.input_text}")
        if req.platform == "Instagram" or req.platform.startswith("Multi"):
            instagram_out = generate_with_gemini(f"Write two short Instagram captions (~50 words each) in {req.tone.lower()} tone:\n{req.input_text}")
        if req.platform == "YouTube" or req.platform.startswith("Multi"):
            youtube_out = generate_with_gemini(f"Write a 30-second YouTube Shorts script in {req.tone.lower()} tone:\n{req.input_text}")

        snippet = (req.input_text or "")[:250]
        c.execute("""
            INSERT INTO history (created_at, input_text_snippet, platform, tone, linkedin_output, instagram_output, youtube_output)
            VALUES (?, ?, ?, ?, ?, ?, ?)
        """, (datetime.now().strftime("%Y-%m-%d %H:%M:%S"), snippet, req.platform, req.tone, linkedin_out, instagram_out, youtube_out))
        conn.commit()

        return {
            "status": "success",
            "linkedin": linkedin_out,
            "instagram": instagram_out,
            "youtube": youtube_out,
        }
    except Exception as e:
        return {"status": "error", "message": str(e)}

@app.get("/history/")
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
    return {"history": data}


# ---------------- GEMINI AI AGENT ----------------
@app.post("/agent/")
def gemini_agent(req: AgentRequest):
    """
    A Gemini AI Agent endpoint for intelligent content repurposing tasks.
    Example tasks:
      - "Summarize"
      - "Analyze tone"
      - "Brainstorm hashtags"
      - "Repurpose for multiple platforms"
    """
    try:
        model = genai.GenerativeModel(MODEL)
        system_prompt = f"""
        You are a creative and analytical content agent.
        Perform the task below based on the given content.

        Task: {req.task}
        Content: {req.content}

        Rules:
        - Be clear, structured, and insightful.
        - If summarizing, make it concise but complete.
        - If repurposing, include multiple platform versions clearly labeled.
        - If analyzing tone, provide specific feedback.
        """

        response = model.generate_content(system_prompt)
        output = response.text if response else "No response from Gemini."

        # Save agent results in DB (optional for reference)
        c.execute("""
        INSERT INTO history (created_at, input_text_snippet, platform, tone, linkedin_output)
        VALUES (?, ?, ?, ?, ?)
        """, (
            datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
            req.content[:250],
            "Gemini Agent",
            req.task,
            output
        ))
        conn.commit()

        return {"status": "success", "task": req.task, "output": output}

    except Exception as e:
        return {"status": "error", "message": str(e)}
