@echo off
echo.
echo ================================================
echo    🚀 BPS Knowledge Graph RAG Server
echo ================================================
echo.
echo 📊 Loading Indonesian statistical data...
echo 🌐 Server akan tersedia di: http://localhost:5000
echo 📱 Frontend interface: http://localhost:5000
echo 🔧 API documentation: http://localhost:5000/docs
echo.
echo 💡 Tekan Ctrl+C untuk menghentikan server
echo ================================================
echo.

REM Pastikan kita di directory yang benar
cd /d "e:\Materi\Materi S1\Semester 4\Pengantar Deep learning\Tubes\Kode program tubes\.venv\kg_rag"

REM Cek apakah file data ada
if exist "data\bps_vector_metadata_indobert.json" (
    echo ✅ Data file ditemukan!
    echo.
) else (
    echo ❌ Error: Data file tidak ditemukan!
    echo 📂 Pastikan file ada di: data\bps_vector_metadata_indobert.json
    pause
    exit /b 1
)

REM Start server
echo 🚀 Memulai server...
python working_server.py

pause
