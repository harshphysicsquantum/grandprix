# Silent Co-Driver — Web Dashboard (MVP)

Your piece of the hackathon build: a working, demoable dashboard that
already runs end-to-end on sample data, with two clearly marked import
points for your teammates' modules.

## 1. Folder structure

```
silent-co-driver/
├── app.py                      # Flask backend — routing + integration wiring
├── ai_engine.py                 # PLACEHOLDER — Teammate 3 replaces this file
├── analytics.py                 # PLACEHOLDER — Teammate 1 replaces this file
├── requirements.txt
├── templates/
│   └── index.html               # Dashboard markup
├── static/
│   ├── css/style.css            # Dark motorsport telemetry theme
│   ├── js/app.js                # Upload, API calls, gauge + charts
│   └── sample_data/
│       └── sample_response.json # Dummy data used by fallback mode
└── uploads/                     # Uploaded audio lands here (gitignored)
```

## 2. Installation (Windows + VS Code)

Open a terminal in the project folder:

```
python -m venv venv
venv\Scripts\activate
pip install -r requirements.txt
```

## 3. Run instructions

```
python app.py
```

Then open **http://127.0.0.1:5000** in your browser.

You'll see two status pills in the header:
- **AI ENGINE · LIVE** or **AI ENGINE · DEMO MODE**
- **ANALYTICS · LIVE** or **ANALYTICS · DEMO MODE**

Right now both will say **DEMO MODE** — that's expected, and correct.
Click **"Use Sample Radio Clip"** → **Analyze** and the full dashboard
(transcript, gauge, metrics, 3 charts, insights) populates from
`sample_response.json`. This is your safety net for the demo — it works
even if a teammate's code never arrives.

## 4. AI integration instructions (for Teammate 3)

Replace the placeholder `ai_engine.py` with a real one that exposes:

```python
def analyze_audio(audio_path: str) -> dict:
    return {
        "transcript": "...",
        "emotion": "angry",       # or calm / tense / focused / etc.
        "stress_score": 0.81,     # float 0.0–1.0
        "confidence": 0.78,       # float 0.0–1.0
    }
```

That's the entire contract. Drop the file into the project root with
this exact filename and function name — `app.py` picks it up
automatically on the next restart, no other changes needed. If it
throws an exception or returns something malformed, the app
automatically falls back to sample data instead of crashing.

## 5. Analytics integration instructions (for Teammate 1)

Replace the placeholder `analytics.py` with a real one that exposes:

```python
def calculate_metrics(stress_score, lap_data) -> dict:
    return {"avg_stress": .., "peak_stress": .., "avg_lap_time": ..,
            "best_lap_time": .., "correlation": .., "total_laps": ..}

def create_stress_timeline() -> dict:
    return {"labels": [...], "values": [...]}

def create_stress_lap_chart() -> dict:
    return {"laps": [...], "lap_times": [...], "stress": [...]}

def generate_insights(metrics) -> list:
    return ["insight 1", "insight 2", ...]
```

Same as above — same filename, same function names, drop-in
replacement. Same automatic fallback if anything errors.

## 6. Demo / fallback mode

Fallback is automatic and per-module:
- If `ai_engine.py` isn't there or errors → transcript/emotion/stress
  come from `sample_response.json`.
- If `analytics.py` isn't there or errors → metrics/charts/insights
  come from `sample_response.json`.
- The dashboard shows a small yellow footer warning when it's running
  on fallback data, so you always know what a judge is actually seeing.

This means you can demo the whole flow **today**, and swap in real
modules the moment teammates finish — even one at a time.

## 7. Testing checklist

- [ ] `python app.py` starts with no errors
- [ ] `/` loads and shows the dashboard header + upload card
- [ ] Status pills show DEMO MODE for both modules initially
- [ ] "Use Sample Radio Clip" → "Analyze" populates all 8 sections
- [ ] Uploading a real audio file enables Analyze and shows the player
- [ ] Uploading a non-audio file is rejected with an error
- [ ] Stress gauge needle position matches the stress score shown
- [ ] All three charts render (timeline, stress vs lap, avg by lap)
- [ ] Insights list shows 3+ bullet points
- [ ] Resize to mobile width — layout stacks to one column, nothing overflows
- [ ] Drop in a real `ai_engine.py` → pill flips to LIVE, no UI changes needed
- [ ] Drop in a real `analytics.py` → pill flips to LIVE, no UI changes needed
- [ ] Kill both real modules (rename files) → app still works via fallback
