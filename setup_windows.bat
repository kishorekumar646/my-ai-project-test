@echo off
echo ============================================
echo   Manisha - Windows Setup
echo ============================================
echo.

echo [1/3] Installing Python dependencies...
pip install -r requirements.txt
if errorlevel 1 (
    echo ERROR: pip install failed. Make sure Python is installed.
    pause
    exit /b 1
)

echo.
echo [2/3] Checking Ollama...
ollama --version >nul 2>&1
if errorlevel 1 (
    echo.
    echo Ollama is not installed.
    echo Please download and install it from: https://ollama.com
    echo Then run this script again.
    pause
    exit /b 1
)
echo Ollama found.

echo.
echo [3/3] Pulling llama3.1 model (4.7 GB - this takes a few minutes)...
ollama pull llama3.1
if errorlevel 1 (
    echo.
    echo Failed to pull llama3.1. Trying smaller model phi3...
    ollama pull phi3
    echo Update config/settings.yaml and set model to: phi3
)

echo.
echo ============================================
echo   Setup complete!
echo   Run Manisha with:
echo     python main.py --text --no-voice
echo ============================================
pause
