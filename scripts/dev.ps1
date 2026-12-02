# PowerShell script to start local development environment
Write-Host "Starting RAG Backend on port 8000..." -ForegroundColor Cyan
Start-Process -NoNewWindow -FilePath ".\.venv\Scripts\python.exe" -ArgumentList "-m uvicorn app.main:app --host 0.0.0.0 --port 8000 --reload" -WorkingDirectory "backend"

Write-Host "Starting RAG Frontend on port 5173..." -ForegroundColor Cyan
npm.cmd --prefix frontend run dev
