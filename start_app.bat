@echo off
setlocal
cd /d "%~dp0"
set PORT=8501

echo Checking Python...
python --version >nul 2>&1
if errorlevel 1 (
    echo Python was not found in PATH. Install Python 3.10+ and check "Add Python to PATH".
    pause
    exit /b 1
)

echo Checking syntax of streamlit_app.py...
python -m py_compile streamlit_app.py
if errorlevel 1 (
    echo Syntax error in streamlit_app.py.
    pause
    exit /b 1
)

echo Launching Marec Insights Studio on port %PORT%...
python -m streamlit run streamlit_app.py --server.port %PORT% --server.headless false
pause