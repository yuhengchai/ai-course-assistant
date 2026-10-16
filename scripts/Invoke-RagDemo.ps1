param(
    [string]$Question = '二手数据有什么优点和限制？',
    [ValidateSet('gemini', 'codex')]
    [string]$Provider = 'gemini',
    [string]$Model = ''
)

$ErrorActionPreference = 'Stop'
$taskProject = Split-Path -Parent $PSScriptRoot
$taskPython = Join-Path $taskProject '.venv\Scripts\python.exe'
if (-not (Test-Path -LiteralPath $taskPython)) {
    throw 'Project virtual environment missing. See README.md.'
}
Write-Host ('本次问题：' + $Question)
Write-Host ('生成入口：' + $Provider)
Write-Host '资料来源：项目原创示例资料；本次不发送课程讲义。'
$taskPreviousKey = [Environment]::GetEnvironmentVariable('GEMINI_API_KEY', 'Process')
$taskSecret = $null
$taskPointer = [IntPtr]::Zero
try {
    if ($Provider -eq 'gemini' -and [string]::IsNullOrWhiteSpace($taskPreviousKey)) {
        $taskSecret = Read-Host 'Paste Gemini API Key locally (input hidden; do not send it to chat)' -AsSecureString
        $taskPointer = [Runtime.InteropServices.Marshal]::SecureStringToBSTR($taskSecret)
        [Environment]::SetEnvironmentVariable('GEMINI_API_KEY',
            [Runtime.InteropServices.Marshal]::PtrToStringBSTR($taskPointer), 'Process')
    }
    Push-Location -LiteralPath $taskProject
    try {
        $taskArguments = @('-m', 'course_assistant', 'ask', $Question, '--source', 'demo', '--provider', $Provider)
        if (-not [string]::IsNullOrWhiteSpace($Model)) { $taskArguments += @('--model', $Model) }
        & $taskPython @taskArguments
        if ($LASTEXITCODE -ne 0) {
            Write-Host 'RAG demo did not complete. Share only the Error line above, never the key.' -ForegroundColor Red
        }
    } finally {
        Pop-Location
    }
} finally {
    [Environment]::SetEnvironmentVariable('GEMINI_API_KEY', $taskPreviousKey, 'Process')
    if ($taskPointer -ne [IntPtr]::Zero) {
        [Runtime.InteropServices.Marshal]::ZeroFreeBSTR($taskPointer)
    }
    if ($null -ne $taskSecret) { $taskSecret.Dispose() }
}
