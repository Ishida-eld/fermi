import google.generativeai as genai
import os
from dotenv import load_dotenv

load_dotenv()

api_key = os.getenv("GEMINI_API_KEY")
if not api_key:
    print("Error: GEMINI_API_KEY not found in .env")
    exit(1)

genai.configure(api_key=api_key)

print("--- Listing Available Models ---")
try:
    for m in genai.list_models():
        if 'generateContent' in m.supported_generation_methods:
            print(m.name)
except Exception as e:
    print(f"Failed to list models: {e}")

print("\n--- Testing gemini-2.5-pro ---")
try:
    model = genai.GenerativeModel('gemini-2.5-pro')
    response = model.generate_content("Hello, can you hear me?")
    print(f"Success! Response: {response.text}")
except Exception as e:
    print(f"Failed to use gemini-2.5-pro: {e}")

print("\n--- Testing gemini-1.5-pro ---")
try:
    model = genai.GenerativeModel('gemini-1.5-pro')
    response = model.generate_content("Hello, can you hear me?")
    print(f"Success! Response: {response.text}")
except Exception as e:
    print(f"Failed to use gemini-1.5-pro: {e}")
