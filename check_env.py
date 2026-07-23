import sys
import os
import ollama
print("Python executable:", sys.executable)
print("Inside a venv:", sys.prefix != sys.base_prefix)

try:
    import streamlit
    print("streamlit is installed — venv packages are visible.")
except ImportError:
    print("streamlit NOT found — this interpreter is not using the venv "
          "with your installed packages.")
    
    response = ollama.chat(model="llama3.1", messages=[{"role": "user", "content": "Say hello."}])
print(response["message"]["content"])