# list_models.py
import google.generativeai as genai
from dotenv import load_dotenv
import os

load_dotenv()
genai.configure(api_key=os.getenv("GEMINI_API_KEY"))

print("\nAvailable models for your API key:\n")
for m in genai.list_models():
    print(m.name)
