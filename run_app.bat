@echo off
setlocal
cd /d "%~dp0"
set PORT=8501

if exist ".venv\Scripts\python.exe" (
    ".venv\Scripts\python.exe" -m streamlit run streamlit_app.py --server.port %PORT% --server.headless false
) else (
    python -m streamlit run streamlit_app.py --server.port %PORT% --server.headless false
)

pause