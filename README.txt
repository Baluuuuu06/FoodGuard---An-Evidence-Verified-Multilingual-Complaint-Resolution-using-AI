FOODGUARD AI — LOCAL SETUP CHECKLIST
===================================

Start with README.md for the project overview, architecture, screenshots,
configuration, testing notes and links to the detailed documentation.

PREREQUISITES
-------------
- Windows 64-bit, Python 3.11 recommended, Node.js 22.12+ (or 24), npm.
- Ollama for local AI inference.
- Internet access for first-time dependency and model downloads.

SETUP
-----
1. Clone or extract the repository to a writable directory.
2. Run setup.bat and review its output.
3. Review the local .env generated from .env.example; keep secrets private.
4. Run start.bat and open http://127.0.0.1:5000.
5. For a fresh database, initialize an administrator in the Admin Portal
   with your own strong credentials. Use synthetic data when testing.
6. Run stop.bat when finished.

TROUBLESHOOTING
---------------
- Check Ollama with: ollama list
- If the configured model is missing: ollama pull qwen2.5:1.5b
- Confirm the Ollama service is running and restart FoodGuard.
- Run diagnose_model.bat for details if the model is not ready.
- Keep complete setup error output; do not ignore dependency or test errors.

DEMO AND SAFETY
---------------
Use the supplied synthetic fixtures in sample_inputs/ (see its README.txt).
FoodGuard is an academic triage prototype. OCR and evidence checks do not
establish food safety or replace human review. Do not use public demonstration
credentials, real complaint data or production databases in local tests.
