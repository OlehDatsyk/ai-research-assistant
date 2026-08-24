@echo off
REM ============================================================
REM Start App.bat
REM Beginner-friendly Windows launcher for AI Research Assistant
REM Double-click this file to set up (first run) and launch the app.
REM ============================================================

title AI Research Assistant - Launcher
cd /d "%~dp0"

echo ======================================================================
echo   AI Research Assistant - Windows Launcher (Was made by Oleh Datsyk)
echo ======================================================================
echo.

REM ---------------------------------------------------------------
REM 1. Verify Python is installed
REM ---------------------------------------------------------------
echo [1/6] Checking for Python...
where python >nul 2>nul
if errorlevel 1 (
    echo.
    echo ERROR: Python was not found on your system.
    echo Please install Python 3.12 or newer from https://www.python.org/downloads/
    echo IMPORTANT: During installation, check the box "Add python.exe to PATH".
    echo.
    pause
    exit /b 1
)
python --version
echo Python found.
echo.

REM ---------------------------------------------------------------
REM 2. Create virtual environment if it doesn't exist
REM ---------------------------------------------------------------
echo [2/6] Checking for virtual environment...
if not exist ".venv\Scripts\activate.bat" (
    echo No virtual environment found. Creating one now...
    python -m venv .venv
    if errorlevel 1 (
        echo.
        echo ERROR: Failed to create the virtual environment.
        pause
        exit /b 1
    )
    echo Virtual environment created.
) else (
    echo Virtual environment already exists.
)
echo.

REM ---------------------------------------------------------------
REM 3. Activate virtual environment
REM ---------------------------------------------------------------
echo [3/6] Activating virtual environment...
call ".venv\Scripts\activate.bat"
if errorlevel 1 (
    echo.
    echo ERROR: Failed to activate the virtual environment.
    pause
    exit /b 1
)
echo Virtual environment activated.
echo.

REM ---------------------------------------------------------------
REM 4. Install missing dependencies
REM ---------------------------------------------------------------
echo [4/6] Checking dependencies (this may take a moment on first run)...
python -m pip install --upgrade pip --quiet
pip install -r requirements.txt --quiet
if errorlevel 1 (
    echo.
    echo ERROR: Failed to install one or more dependencies.
    echo Check your internet connection and try again.
    pause
    exit /b 1
)
echo Dependencies are up to date.
echo.

REM ---------------------------------------------------------------
REM 5. Verify .env file exists and has an API key
REM ---------------------------------------------------------------
echo [5/6] Checking configuration...
if not exist ".env" (
    echo.
    echo WARNING: No .env file was found.
    echo Chat and research features require an OpenAI API key.
    echo See INSTRUCTION.md, Section 9, for setup steps.
    echo.
) else (
    findstr /R /C:"OPENAI_API_KEY=.\+" ".env" >nul 2>nul
    if errorlevel 1 (
        echo.
        echo WARNING: OPENAI_API_KEY appears to be empty in your .env file.
        echo Chat and research features will not work until you add a valid key.
        echo See INSTRUCTION.md, Section 9, for setup steps.
        echo.
    ) else (
        echo Configuration file found.
    )
)
echo.

REM ---------------------------------------------------------------
REM 6. Launch the application
REM ---------------------------------------------------------------
echo [6/6] Starting AI Research Assistant...
echo.
echo The app will be available at: http://localhost:8000
echo Press CTRL+C in this window to stop the server.
echo.

python main.py

REM If the server exits (crash or Ctrl+C), keep the window open so
REM the user can read any error messages.
echo.
echo ==============================================================
echo The application has stopped.
if errorlevel 1 (
    echo It looks like an error occurred - scroll up to see details.
)
echo ==============================================================
pause
