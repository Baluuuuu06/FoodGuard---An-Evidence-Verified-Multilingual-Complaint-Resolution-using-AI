@echo off
setlocal
echo ===== OLLAMA INSTALLATION =====
where ollama
if errorlevel 1 echo ERROR: Ollama command not found. Install Ollama from https://ollama.com/download
echo.
echo ===== OLLAMA VERSION =====
ollama --version
echo.
echo ===== MODEL LIST =====
ollama list
echo.
echo ===== LOCAL API TEST =====
curl -i http://127.0.0.1:11434/api/tags
echo.
echo ===== EXPECTED MODEL =====
echo qwen2.5:1.5b
echo.
echo If the model is absent, run: ollama pull qwen2.5:1.5b
echo If curl cannot connect, open/restart the Ollama Windows app.
pause
