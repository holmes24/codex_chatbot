$ErrorActionPreference = 'Stop'
Set-Location -LiteralPath $PSScriptRoot
& .\.venv\Scripts\uvicorn.exe assistant_app:app --host 127.0.0.1 --port 8766
exit $LASTEXITCODE
