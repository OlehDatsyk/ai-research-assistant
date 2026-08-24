#!/bin/bash
# ============================================================
# Start App (Mac).command
# Beginner-friendly macOS launcher for AI Research Assistant
# Double-click this file in Finder to set up (first run) and
# launch the app. If macOS blocks it, right-click -> Open once.
# ============================================================

# Move into the folder this script lives in, so it works no
# matter where it's double-clicked from.
cd "$(dirname "$0")" || exit 1

echo "===================================================================="
echo "  AI Research Assistant - macOS Launcher (Was made by Oleh Datsyk)"
echo "===================================================================="
echo ""

# ---------------------------------------------------------------
# 1. Verify Python is installed
# ---------------------------------------------------------------
echo "[1/6] Checking for Python..."
if ! command -v python3 >/dev/null 2>&1; then
    echo ""
    echo "ERROR: Python 3 was not found on your system."
    echo "Install it with 'brew install python@3.12' or from"
    echo "https://www.python.org/downloads/"
    echo ""
    read -n 1 -s -r -p "Press any key to close this window..."
    exit 1
fi
python3 --version
echo "Python found."
echo ""

# ---------------------------------------------------------------
# 2. Create virtual environment if it doesn't exist
# ---------------------------------------------------------------
echo "[2/6] Checking for virtual environment..."
if [ ! -f ".venv/bin/activate" ]; then
    echo "No virtual environment found. Creating one now..."
    python3 -m venv .venv
    if [ $? -ne 0 ]; then
        echo ""
        echo "ERROR: Failed to create the virtual environment."
        read -n 1 -s -r -p "Press any key to close this window..."
        exit 1
    fi
    echo "Virtual environment created."
else
    echo "Virtual environment already exists."
fi
echo ""

# ---------------------------------------------------------------
# 3. Activate virtual environment
# ---------------------------------------------------------------
echo "[3/6] Activating virtual environment..."
# shellcheck disable=SC1091
source ".venv/bin/activate"
if [ $? -ne 0 ]; then
    echo ""
    echo "ERROR: Failed to activate the virtual environment."
    read -n 1 -s -r -p "Press any key to close this window..."
    exit 1
fi
echo "Virtual environment activated."
echo ""

# ---------------------------------------------------------------
# 4. Install missing dependencies
# ---------------------------------------------------------------
echo "[4/6] Checking dependencies (this may take a moment on first run)..."
python3 -m pip install --upgrade pip --quiet
pip install -r requirements.txt --quiet
if [ $? -ne 0 ]; then
    echo ""
    echo "ERROR: Failed to install one or more dependencies."
    echo "Check your internet connection and try again."
    read -n 1 -s -r -p "Press any key to close this window..."
    exit 1
fi
echo "Dependencies are up to date."
echo ""

# ---------------------------------------------------------------
# 5. Verify .env file exists and has an API key
# ---------------------------------------------------------------
echo "[5/6] Checking configuration..."
if [ ! -f ".env" ]; then
    echo ""
    echo "WARNING: No .env file was found."
    echo "Chat and research features require an OpenAI API key."
    echo "See INSTRUCTION.md, Section 9, for setup steps."
    echo ""
else
    if grep -Eq '^OPENAI_API_KEY=.+' ".env"; then
        echo "Configuration file found."
    else
        echo ""
        echo "WARNING: OPENAI_API_KEY appears to be empty in your .env file."
        echo "Chat and research features will not work until you add a valid key."
        echo "See INSTRUCTION.md, Section 9, for setup steps."
        echo ""
    fi
fi
echo ""

# ---------------------------------------------------------------
# 6. Launch the application
# ---------------------------------------------------------------
echo "[6/6] Starting AI Research Assistant..."
echo ""
echo "The app will be available at: http://localhost:8000"
echo "Press CTRL+C in this window to stop the server."
echo ""

python3 main.py
APP_EXIT_CODE=$?

echo ""
echo "=============================================================="
echo "The application has stopped."
if [ $APP_EXIT_CODE -ne 0 ]; then
    echo "It looks like an error occurred - scroll up to see details."
fi
echo "=============================================================="
read -n 1 -s -r -p "Press any key to close this window..."
