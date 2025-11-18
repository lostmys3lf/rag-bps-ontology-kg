@echo off
REM Startup script for BPS Indonesia RAG QA System
echo Starting BPS Indonesia RAG QA System...
echo.

REM Change to backend directory
cd /d "e:\Materi\Materi S1\Semester 4\Pengantar Deep learning\Tubes\Kode program tubes\.venv\backend"

REM Check if we're in the right directory
if not exist "app\main.py" (
    echo ERROR: main.py not found. Please check the path.
    pause
    exit /b 1
)

REM Check if static directory exists
if not exist "app\static" (
    echo ERROR: Static directory not found at app\static
    pause
    exit /b 1
)

REM Check if templates directory exists  
if not exist "app\templates" (
    echo ERROR: Templates directory not found at app\templates
    pause
    exit /b 1
)

echo All directories found. Starting server...
echo.
echo Server will be available at: http://127.0.0.1:8000
echo Press Ctrl+C to stop the server
echo.

REM Start the server (without reload to avoid multiprocessing issues)
uvicorn app.main:app --host 127.0.0.1 --port 8000 --log-level info

pause
