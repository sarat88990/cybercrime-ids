# Cybercrime IDS

Citizen Crime Reporter UI and network intrusion detection project using Flask.

The primary interface follows the citizen-facing screens shown in the
`2021wb86803.pdf` report: landing page, account screens, dashboard, crime
report form, and report detail. The original network IDS interface remains
available at `/network-dashboard` and uses a deterministic demo engine until
the real detection model is trained.

## Local setup

```powershell
py -3.11 -m venv .venv
.\.venv\Scripts\python.exe -m pip install --upgrade pip
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
```

TensorFlow is intentionally not installed during the initial lightweight setup.

## Run the UI demo

```powershell
.\.venv\Scripts\python.exe app.py
```

Open `http://127.0.0.1:5000`.

## Deploy to Render

The repository includes `render.yaml` for a free Render web service. Push this
repository to GitHub, then create a Render Blueprint from the repository and
approve the `cybercrime-ids` service.

Live demo: https://cybercrime-ids-3xou.onrender.com

The Render service uses:

- Build command: `pip install -r requirements-deploy.txt`
- Start command: `gunicorn app:app`
- Free web-service plan

The citizen UI includes:

- Dark landing page with the report's six feature cards
- Sign-in and create-account screens
- Quick-action dashboard
- Report form with a local AI-classification demo
- Report-detail screen with status controls

The original network IDS demo includes:

- Eight replay samples for the IDS class contract
- Demo prediction probabilities and indicative counters
- CSV upload validation
- Session prediction history
- Nine-model comparison status
- Optional keyword-rule report form

The network demo mode is visible in the UI and health response. Replace
`src/demo_engine.py` only after the real dataset and trained model are ready.

## Keep Ollama active

The UI demo does not need Ollama. These commands are for using the local
`qwen3.5:4b` model with Continue or another local tool.

Start a separate terminal and refresh the model every hour:

```powershell
cd C:\Users\91950\cybercrime-ids
powershell -NoProfile -ExecutionPolicy Bypass -File ".\scripts\ollama-maintainer.ps1" -IntervalMinutes 60
```

For a one-time check immediately before a command:

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File ".\scripts\ensure-ollama.ps1"
```

To run a command only after Ollama is ready:

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File ".\scripts\run-with-ollama.ps1" -Command "gh" -Arguments "copilot,suggest"
```

If Ollama is not running, the scripts start
`$env:LOCALAPPDATA\Programs\Ollama\ollama.exe serve` in the background. The
model request uses `keep_alive: -1`, which keeps the model loaded until Ollama
is stopped or the computer is restarted.

## Citizen Crime Reporter authentication

The reporter routes are protected by a Flask session. User credentials and
reporter data are stored in `instance/cybercrime.db`; passwords are saved as
Werkzeug password hashes, not plain text.

The test account is stored in the SQLite database rather than in application
source code. The database is initialized automatically when the application
starts.
