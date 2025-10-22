# Web Robot (Playwright + Flask) - Sample Project

###### A simple Python automation project using Playwright for browser control and Flask for API interaction.

## What this repo contains
 - `robot.py` — Playwright automation: logs into a page and scans for targets.
 - `robot_api.py` — Simple Flask API that exposes `/health` and `/run-login`.
 - `Test_Login.html` — Local HTML page used for automation testing.
 - `requirements.txt` — Python packages needed.
 - `.gitignore` — recommended ignores.

## Requirements
 - Python 3.10+ (3.9 may work, but 3.10+ recommended)
 - pip

## Setup (local reproducible steps)

1. Create & activate a virtual environment (recommend):
    ```bash
    python -m venv venv
   venv\Scripts\activate
   ```
   
2. Install dependencies:
    ```bash
   pip install -r requirements.txt
   ```
   
3. Install Playwright browser binaries:
    ```bash
   python -m playwright install
   ```
   
---

## Running (API)

1. Start the Flask server:
    ```bash
   python robot_api.py
   ```
    By default, server runs at http://0.0.0.0:5000.

2. Check health:
 - Open http://127.0.0.1:5000/health in a browser or:
    ```bash
   curl http://127.0.0.1:5000/health
   ```
   
3. Trigger the automation (GET or POST):
 - GET (quick test from browser):
   - Open http://127.0.0.1:5000/run-login in a browser.
 - POST (override default):
    ```bash
   curl -X POST http://127.0.0.1:5000/run-login \
   -H "Content-Type: application/json" \
   -d '{"login_url": "file:///path/to/Test_login.html", "targets": ["#account-balance"], "headless": true}'
   ```

---
   
### Notes
 - Make sure your local `Test_Login.html` file path is correct when testing.
 - You can edit `robot.py` to change target selectors or headless behavior if desired.