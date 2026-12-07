Set-Location -Path $PSScriptRoot

# Find an open port starting at 8501
$Port = 8501
foreach ($p in 8501..8520) {
    if (-not (Get-NetTCPConnection -LocalPort $p -ErrorAction SilentlyContinue)) {
        $Port = $p
        break
    }
}

Write-Host "Starting Marec Insights Studio on port $Port..." -ForegroundColor Cyan

# Start Streamlit silently in the background (headless so no extra browser tab opens)
$ServerProcess = Start-Process -FilePath "python" `
    -ArgumentList "-m streamlit run streamlit_app.py --server.port $Port --server.headless true" `
    -WorkingDirectory $PSScriptRoot `
    -WindowStyle Minimized `
    -PassThru

# Wait until the local server is ready
$Url = "http://localhost:$Port"
for ($i = 0; $i -lt 30; $i++) {
    Start-Sleep -Milliseconds 500
    try {
        $resp = Invoke-WebRequest -Uri $Url -UseBasicParsing -TimeoutSec 1 -ErrorAction Stop
        if ($resp.StatusCode -eq 200) { break }
    } catch {}
}

# Open in a standalone desktop app window (Microsoft Edge or Google Chrome)
$Edge = "${env:ProgramFiles(x86)}\Microsoft\Edge\Application\msedge.exe"
$Chrome = "$env:ProgramFiles\Google\Chrome\Application\chrome.exe"

if (Test-Path $Edge) {
    Start-Process -FilePath $Edge -ArgumentList "--app=$Url --window-size=1400,900" -Wait
} elseif (Test-Path $Chrome) {
    Start-Process -FilePath $Chrome -ArgumentList "--app=$Url --window-size=1400,900" -Wait
} else {
    Start-Process $Url
}

# Automatically stop the background Streamlit server when you close the app window
if ($ServerProcess -and -not $ServerProcess.HasExited) {
    Stop-Process -Id $ServerProcess.Id -Force -ErrorAction SilentlyContinue
}
