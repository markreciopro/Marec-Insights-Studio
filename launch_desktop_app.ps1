Set-Location -Path $PSScriptRoot
$Port = 8501
foreach ($p in 8501..8520) {
    if (-not (Get-NetTCPConnection -LocalPort $p -ErrorAction SilentlyContinue)) {
        $Port = $p
        break
    }
}

$ServerProcess = Start-Process -FilePath "python" `
    -ArgumentList "-m streamlit run streamlit_app.py --server.port $Port --server.headless true" `
    -WorkingDirectory $PSScriptRoot `
    -WindowStyle Minimized `
    -PassThru

$Url = "http://localhost:$Port"
for ($i = 0; $i -lt 30; $i++) {
    Start-Sleep -Milliseconds 500
    try {
        $resp = Invoke-WebRequest -Uri $Url -UseBasicParsing -TimeoutSec 1 -ErrorAction Stop
        if ($resp.StatusCode -eq 200) { break }
    } catch {}
}

$Edge = "${env:ProgramFiles(x86)}\Microsoft\Edge\Application\msedge.exe"
$Chrome = "$env:ProgramFiles\Google\Chrome\Application\chrome.exe"

if (Test-Path $Edge) {
    Start-Process -FilePath $Edge -ArgumentList "--app=$Url --window-size=1400,900" -Wait
} elseif (Test-Path $Chrome) {
    Start-Process -FilePath $Chrome -ArgumentList "--app=$Url --window-size=1400,900" -Wait
} else {
    Start-Process $Url
}

if ($ServerProcess -and -not $ServerProcess.HasExited) {
    Stop-Process -Id $ServerProcess.Id -Force -ErrorAction SilentlyContinue
}
