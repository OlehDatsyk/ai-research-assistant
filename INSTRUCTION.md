# INSTRUCTION.md - Complete Beginner's Setup & Usage Guide

Welcome! This guide assumes you have **never** used Python, Git, Visual
Studio Code, a terminal, virtual environments, FastAPI, or APIs before.
Follow it top to bottom and you'll have the AI Research Assistant running
on your computer.

> 🛑 **Read this first - Security Notice**
>
> This project folder includes a file named `.env`. That file already has
> an OpenAI API key written inside it. An API key is like a password that
> lets a program spend money on your behalf through OpenAI's service.
>
> **That key must be treated as already exposed/compromised** (for
> example, if it was ever shared, emailed, uploaded anywhere, or put in a
> chat), and should be **revoked/deleted and replaced** before you rely on
> this project. Section [9. Configuring Your API Key](#9-configuring-your-api-key)
> explains exactly how to do this safely. Never skip this step - an
> exposed key can be used by strangers to run up charges on your account.

---

## Table of Contents

1. [What This Application Does](#1-what-this-application-does)
2. [Installing Python](#2-installing-python)
3. [Installing Git](#3-installing-git)
4. [Installing Visual Studio Code](#4-installing-visual-studio-code)
5. [Required VS Code Extensions](#5-required-vs-code-extensions)
6. [Opening the Project](#6-opening-the-project)
7. [Creating a Virtual Environment](#7-creating-a-virtual-environment)
8. [Activating the Virtual Environment](#8-activating-the-virtual-environment)
9. [Configuring Your API Key](#9-configuring-your-api-key)
10. [Installing Dependencies](#10-installing-dependencies)
11. [Running the Application](#11-running-the-application)
12. [Testing the Application](#12-testing-the-application)
13. [Using Every Feature](#13-using-every-feature)
14. [Troubleshooting](#14-troubleshooting)
15. [FAQ](#15-faq)
16. [Common Mistakes](#16-common-mistakes)
17. [Security Recommendations](#17-security-recommendations)
18. [Next Learning Steps](#18-next-learning-steps)

---

## 1. What This Application Does

The **AI Research Assistant** is a website that runs on your own
computer. It lets you:

- Chat with an AI assistant that can search the web, do math, read
  Wikipedia, read PDFs, summarize text, and translate text.
- Ask it to write a full structured research report on any topic (with
  an executive summary, key findings, pros/cons, recommendations, and
  sources).
- Browse and export past conversations and reports.

It is built with **Python**, a web framework called **FastAPI**, and it
talks to **OpenAI's API** to generate AI responses. Nothing here requires
prior programming knowledge to run - just follow the steps below.

---

## 2. Installing Python

Python is the programming language this project is written in. You need
version **3.12 or newer**.

### Windows

1. Go to <https://www.python.org/downloads/>.
2. Click the yellow **Download Python** button.
3. Run the installer.
4. **Important:** on the first installer screen, check the box that says
   **"Add python.exe to PATH"** before clicking Install. If you miss
   this, the terminal won't recognize the `python` command later.
5. Click **Install Now** and wait for it to finish.

### macOS

1. Go to <https://www.python.org/downloads/> and download the macOS
   installer, **or**, if you already use [Homebrew](https://brew.sh/),
   open Terminal and run:
   ```bash
   brew install python@3.12
   ```
2. Run the downloaded installer if you used the website option.

### Checking it worked

Open a terminal (see [Section 6](#6-opening-the-project) for how) and
type:

```bash
python3 --version
```

On Windows you may need `python --version` instead. You should see
something like `Python 3.12.4`. If you see "command not found," restart
your computer and try again - this fixes most PATH issues.

---

## 3. Installing Git

Git is a tool for downloading and managing code projects. You only need
it if you're downloading this project from GitHub (if you already have
the project folder on your computer, e.g. from a zip file, you can skip
to [Section 4](#4-installing-visual-studio-code)).

### Windows

1. Download the installer from <https://git-scm.com/download/win>.
2. Run it and click **Next** through the default options - the defaults
   are fine for beginners.

### macOS

1. Open Terminal and type:
   ```bash
   git --version
   ```
2. If Git isn't installed, macOS will prompt you to install the
   "Command Line Developer Tools" - click **Install** and wait.

### Checking it worked

```bash
git --version
```

You should see something like `git version 2.43.0`.

---

## 4. Installing Visual Studio Code

Visual Studio Code (VS Code) is a free code editor - think of it as a
more powerful version of Notepad, built for programming.

1. Go to <https://code.visualstudio.com/>.
2. Click **Download** for your operating system.
3. Run the installer and accept the defaults.

---

## 5. Required VS Code Extensions

Extensions add features to VS Code. Install these:

1. Open VS Code.
2. Click the **Extensions** icon in the left sidebar (it looks like four
   squares, one detached).
3. Search for and install each of the following:
   - **Python** (by Microsoft) - enables Python support, debugging, and
     interpreter selection.
   - **Pylance** (by Microsoft) - usually installs automatically with
     Python; gives better code hints.
4. (Optional but nice) **Even Better TOML** - for editing config files.

---

## 6. Opening the Project

### Opening a terminal

- **Windows**: Press the Windows key, type `cmd` or `PowerShell`, press
  Enter.
- **macOS**: Press `Cmd + Space`, type `Terminal`, press Enter.

### Opening the project folder in VS Code

1. In VS Code, go to **File -> Open Folder...**
2. Select the `ai-research-assistant` folder (the one containing
   `main.py`).
3. VS Code will open with the file tree visible on the left.
4. Open the built-in terminal inside VS Code with **Terminal -> New
   Terminal** (or the shortcut `` Ctrl+` ``). All commands below can be
   typed into this terminal.

---

## 7. Creating a Virtual Environment

A **virtual environment** is an isolated folder that holds just the
Python packages this project needs, so it doesn't clash with anything
else on your computer. Always use one.

In the terminal, inside the project folder, run:

```bash
python3 -m venv .venv
```

(On Windows, use `python` instead of `python3` if that's what worked in
Section 2.)

This creates a new folder called `.venv`. You only need to do this
**once** per project.

---

## 8. Activating the Virtual Environment

You need to "activate" the environment every time you open a new
terminal to work on this project.

**Windows (Command Prompt):**
```bash
.venv\Scripts\activate.bat
```

**Windows (PowerShell):**
```powershell
.venv\Scripts\Activate.ps1
```

> If PowerShell blocks the script with a "running scripts is disabled"
> error, run this once: `Set-ExecutionPolicy -Scope CurrentUser
> RemoteSigned`, then try activating again.

**macOS / Linux:**
```bash
source .venv/bin/activate
```

You'll know it worked because your terminal prompt will now start with
`(.venv)`.

To turn it off later, type `deactivate`.

---

## 9. Configuring Your API Key

This app needs an **OpenAI API key** to power its chat and research
features.

### Step 1 - Revoke the key that shipped with this project

The `.env` file included with this project already contains a real
OpenAI API key. Treat that key as compromised and do **not** keep using
it:

1. Go to <https://platform.openai.com/api-keys> and sign in.
2. Find the key that matches the one in `.env` (you can identify it by
   its name/creation date if you don't recognize the value) and click
   **Revoke**.
3. Click **Create new secret key** to generate a fresh one.
4. Copy the new key immediately - OpenAI only shows it once.

### Step 2 - Put your new key in `.env`

1. In VS Code's file tree, open the `.env` file (it's in the main
   project folder - you may need to enable "show hidden files" in your
   OS file explorer to see it, though VS Code shows it by default).
2. Find the line:
   ```
   OPENAI_API_KEY=...
   ```
3. Replace everything after the `=` with your new key, e.g.:
   ```
   OPENAI_API_KEY=sk-your-new-key-here
   ```
4. Save the file (`Ctrl+S` / `Cmd+S`).

### Step 3 - Never share this file

Do not upload `.env`, paste it into a chat, or commit it to GitHub. See
[Section 17](#17-security-recommendations) for more on this.

> **Optional:** `SERPAPI_API_KEY` in `.env` can be left blank. Web search
> automatically falls back to a free DuckDuckGo-based search when no
> SerpAPI key is set.

---

## 10. Installing Dependencies

Dependencies are the external packages this project relies on (FastAPI,
LangChain, etc.), listed in `requirements.txt`.

With your virtual environment **activated** (you should see `(.venv)` in
your prompt), run:

```bash
pip install --upgrade pip
pip install -r requirements.txt
```

This may take a minute or two - it's downloading everything the project
needs.

---

## 11. Running the Application

With the virtual environment activated and dependencies installed, run:

```bash
python main.py
```

or, equivalently:

```bash
uvicorn main:app --reload
```

You should see log output ending in something like:

```
INFO | Starting AI Research Assistant (env=development)
```

Now open your web browser and go to:

```
http://localhost:8000
```

You should see the AI Research Assistant workspace. To stop the server,
click back in the terminal and press `Ctrl+C`.

> **Beginner shortcut:** once everything above is set up once, you can
> use the double-click startup scripts described in the main project
> instructions (`Start App.bat` on Windows, `Start App (Mac).command` on
> macOS) to launch the app without typing commands each time.

---

## 12. Testing the Application

This project includes automated tests that check the code works
correctly. With your virtual environment activated, run:

```bash
pytest
```

You should see a series of lines ending in something like
`X passed in Y s`. If any tests fail, it usually means a dependency
didn't install correctly - try re-running Section 10.

---

## 13. Using Every Feature

Once the app is running at `http://localhost:8000`, here's what you can
do:

### Chat

- Type a question into the box at the bottom of the **Workspace** page
  and click **Send**.
- The assistant ("Aria") will answer, using tools like web search when
  it needs current information.
- Your conversation is saved automatically and appears in the
  **Conversations** list on the left.

### Research Mode

1. In the left sidebar, type a topic into the **Research Mode** box.
2. Choose a depth:
   - **Quick** - 2 sub-questions researched (fastest).
   - **Standard** - 4 sub-questions.
   - **Deep** - 6 sub-questions (most thorough, slowest).
3. Click **Start research**.
4. Watch the **Agent Workflow** panel show progress through Planning ->
   Tool Selection & Execution -> Reasoning -> Final Report.
5. When it's done, click **View report** to see the full structured
   report.

### History & Reports Dashboard

- Click **History & Reports** in the top navigation to see all past
  conversations and generated reports in one place.

### Viewing / Exporting a Report

- Open any report from the dashboard or research panel.
- Use the export buttons to download it as **Markdown (.md)**, **plain
  text (.txt)**, or **JSON (.json)**.

### API Docs (for the curious / developers)

- Visit `http://localhost:8000/docs` for an interactive page where you
  can try every API endpoint directly, without writing any code.

### Dark Mode

- Click the toggle switch in the top-right corner to switch between
  light and dark themes.

---

## 14. Troubleshooting

| Problem | Likely Fix |
|---|---|
| `python3: command not found` | Reinstall Python and make sure "Add to PATH" was checked (Windows), or restart your terminal. |
| `(.venv)` doesn't appear after activating | Make sure you're running the activation command from inside the project folder, and that `.venv` exists (re-run Section 7 if needed). |
| `ModuleNotFoundError: No module named 'fastapi'` | Your virtual environment isn't activated, or Section 10 wasn't completed. Re-activate, then re-run `pip install -r requirements.txt`. |
| Page loads but chat/research fails with an error | Your `.env` API key is missing, invalid, or was revoked. Check Section 9. |
| `401 Unauthorized` in the terminal logs | Same as above - the OpenAI key is invalid or expired. |
| Port 8000 already in use | Another program is using that port. Run `uvicorn main:app --reload --port 8001` and visit `http://localhost:8001` instead. |
| Research jobs stay stuck on "pending" | Check the terminal for error logs - this almost always means the API key is missing or invalid. |
| PowerShell won't let me activate the virtual environment | Run `Set-ExecutionPolicy -Scope CurrentUser RemoteSigned` once, then try again. |

---

## 15. FAQ

**Do I need to pay for anything?**
You need an OpenAI account with billing set up to use their API - check
current pricing at platform.openai.com. Web search (via DuckDuckGo) and
Wikipedia lookups are free and don't require any paid key.

**Can I use this without an internet connection?**
No - it needs the internet both to reach OpenAI's servers and to perform
web searches.

**Where is my data stored?**
Locally, in a SQLite database file at `data/app.db` inside the project
folder. Nothing is sent anywhere except to OpenAI (for AI responses) and
to search engines (for web search results).

**Can other people on my network access this?**
By default it's only accessible from your own computer at `localhost`.
Making it accessible to others requires additional configuration and
isn't recommended for beginners.

**What does "Depth" mean in Research Mode?**
It controls how many sub-questions the AI investigates before writing
its final report - more sub-questions means a more thorough (but
slower) report.

---

## 16. Common Mistakes

- **Forgetting to activate the virtual environment** before running
  `pip install` or `python main.py` - you'll get "module not found"
  errors.
- **Leaving the OpenAI key blank** - chat and research features will
  fail.
- **Reusing the API key that came with this project** instead of
  revoking it and creating your own (see Section 9) - treat the
  original key as burned.
- **Closing the terminal** thinking it stops just that window - this
  actually stops the running server too.
- **Editing files while the server is running and expecting instant
  changes** - the `--reload` flag (used by default) handles this
  automatically for most files, but a full restart is sometimes needed.

---

## 17. Security Recommendations

- **Never share your `.env` file** with anyone, in a support ticket, in
  a chat, or on GitHub.
- **Revoke any API key** the moment you suspect it's been seen by anyone
  else, including AI assistants, screenshots, screen shares, or public
  repositories.
- **Set spending limits** on your OpenAI account (under Billing) so a
  leaked key can't run up unlimited charges.
- **Don't commit `.env` to Git.** Add a `.gitignore` file that excludes
  it before pushing this project to GitHub (see `PROJECT_REVIEW.md` for
  details, since this project is currently missing one).
- **Keep dependencies updated** periodically with `pip list --outdated`
  to pick up security fixes.

---

## 18. Next Learning Steps

Once you're comfortable running this project, here are good next steps:

1. Read `docs/architecture.md` in this project - it explains how the AI
   agent, memory, and tools all fit together.
2. Learn basic Python from a free resource like
   [official Python tutorial](https://docs.python.org/3/tutorial/).
3. Learn the basics of **FastAPI** at <https://fastapi.tiangolo.com/> -
   it's what powers this project's backend.
4. Learn about **LangChain** and **LangGraph** (used for the AI agent
   logic) at <https://python.langchain.com/> and
   <https://langchain-ai.github.io/langgraph/>.
5. Try modifying something small - e.g., add a new tool to
   `services/toolbox.py` - to get hands-on experience.
6. Learn Git basics so you can track your own changes and eventually
   publish your own version on GitHub.

Good luck, and enjoy exploring the project!
