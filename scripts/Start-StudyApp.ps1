param([ValidateRange(1024, 65535)][int]$Port = 8501)
$ErrorActionPreference = 'Stop'
$taskProject = Split-Path -Parent $PSScriptRoot
$taskPython = Join-Path $taskProject '.venv\Scripts\python.exe'
if (-not (Test-Path -LiteralPath $taskPython)) { throw 'Project virtual environment missing. See README.md.' }
Write-Host ("本地学习工作台：http://127.0.0.1:" + $Port)
Write-Host '保持此窗口运行。按 Ctrl+C 停止。启动和检索不会自动调用云端模型。'
Push-Location -LiteralPath $taskProject
try {
    & $taskPython -m streamlit run app.py --server.address 127.0.0.1 --server.port $Port --server.headless true --browser.gatherUsageStats false
} finally { Pop-Location }
