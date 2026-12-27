FOODGUARD - EVIDENCE-VERIFIED MULTILINGUAL COMPLAINT RESOLUTION USING AI

LOCAL LLM
Qwen2.5 1.5B Instruct through Ollama (CPU/local machine).
No cloud API key is needed. Prompts and responses are sent to the local
Ollama service at http://127.0.0.1:11434.

REQUIREMENTS
- Windows 64-bit
- Python 3.11 (64-bit) with Python Launcher (py)
- Ollama for Windows
- Internet for the first-time package and model downloads
- RAM: 8 GB recommended; more memory improves performance

FIRST-TIME SETUP
1. Install Python 3.11 (64-bit).
2. Install Ollama from https://ollama.com/download.
3. Extract this ZIP into a normal writable folder.
4. Double-click setup.bat and wait until it says SETUP COMPLETE.
   This installs Python dependencies, downloads qwen2.5:1.5b, and tests
   a real model response plus PDF, image OCR and audio extraction.
5. Double-click start.bat to launch FoodGuard.
6. Open http://127.0.0.1:5000 in your browser.

IF THE MODEL DOES NOT RESPOND
- Open Command Prompt and run: ollama list
- Confirm qwen2.5:1.5b appears.
- Run: ollama pull qwen2.5:1.5b
- Confirm Ollama is running, then double-click start.bat.
- If setup fails, keep the full error text; do not ignore it.

ADMIN LOGIN
ID: sacetcsestudent
Password: sacetcsestudent

NOTES
- Model inference is local and can be slow on CPU.
- This prototype does not establish that food is safe or unsafe.
- Image processing extracts visible text (OCR); it does not detect spoilage.
- Human review is required for consequential safety/refund decisions.
- Database, templates, static assets, sample inputs and uploaded sample
  evidence from the supplied project are retained in this package.


DASHBOARD STATUS / TROUBLESHOOTING
The dashboard now shows the exact reason the model is not ready:
- Ollama not running: open the Ollama Windows app or restart it.
- Model missing: run `ollama pull qwen2.5:1.5b`.
- Ready: Ollama API and the exact configured model tag are detected.
Run diagnose_model.bat and share its complete output if it still fails.
The app does not silently claim the model is ready if the local API is down.
