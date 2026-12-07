Set-Location -Path $PSScriptRoot
Write-Host "Pulling latest updates from GitHub..." -ForegroundColor Cyan
git pull origin main
Write-Host "Starting Marec Insights Studio..." -ForegroundColor Cyan
python -m pip install -r requirements.txt --quiet
python -m streamlit run streamlit_app.py --server.headless false
