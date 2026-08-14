# Silent Co-Driver

A real-time driver stress and emotion analysis dashboard built for the hackathon.

Silent Co-Driver analyzes driver radio/audio recordings and presents:

* 🎙️ Speech transcript
* 🧠 Detected emotional state
* 📊 Stress score
* 🎯 Confidence score
* 🏎️ Lap-time and stress analytics
* 📈 Stress timeline
* 💡 Automated driving insights

The dashboard includes a **demo/fallback mode**, so the application remains fully demoable even when the AI or analytics modules are unavailable.

## Project Structure

```text
silent-co-driver/
│
├── app.py                         # Flask backend and integration layer
├── ai_engine.py                   # AI/audio analysis module
├── analytics.py                   # Stress/lap analytics module
├── requirements.txt               # Python dependencies
├── README.md
├── .gitignore
│
├── templates/
│   └── index.html                 # Dashboard UI
│
├── static/
│   ├── css/
│   │   └── style.css              # Dashboard styling
│   ├── js/
│   │   └── app.js                # Frontend logic
│   └── sample_data/
│       └── sample_response.json   # Demo/fallback data
│
└── uploads/
    └── .gitkeep                   # Uploaded audio is not committed
```

## Requirements

* Python 3.10+
* pip
* A modern web browser
* Windows, macOS, or Linux

The project is designed to run locally and does not depend on a specific computer or folder path.

## Installation

### 1. Clone the repository

```bash
git clone https://github.com/YOUR_USERNAME/silent-co-driver.git
cd silent-co-driver
```

### 2. Create a virtual environment

#### Windows

```powershell
python -m venv venv
venv\Scripts\activate
```

#### macOS / Linux

```bash
python3 -m venv venv
source venv/bin/activate
```

### 3. Install dependencies

```bash
pip install -r requirements.txt
```

## Run the Dashboard

Start the Flask server:

```bash
python app.py
```

Then open:

```text
http://127.0.0.1:5000
```

The dashboard should load immediately.

## Demo Mode

The repository contains sample data so that the application can be demonstrated without the complete AI pipeline.

Click:

**Use Sample Radio Clip → Analyze**

The dashboard will populate with:

* Transcript
* Emotion
* Stress score
* Confidence
* Metrics
* Stress timeline
* Stress/lap chart
* Lap analytics
* Driving insights

Demo mode is intentional. It allows the frontend and backend to be demonstrated independently of the AI and analytics modules.

The dashboard displays the current module status so it is clear whether real or fallback data is being used.

## AI Engine Integration

The AI module must expose:

```python
def analyze_audio(audio_path: str) -> dict:
    return {
        "transcript": "...",
        "emotion": "angry",
        "stress_score": 0.81,
        "confidence": 0.78,
    }
```

### Required fields

| Field          | Type    | Range                            |
| -------------- | ------- | -------------------------------- |
| `transcript`   | `str`   | Any valid transcript             |
| `emotion`      | `str`   | e.g. calm, tense, angry, focused |
| `stress_score` | `float` | `0.0 – 1.0`                      |
| `confidence`   | `float` | `0.0 – 1.0`                      |

Replace the implementation inside:

```text
ai_engine.py
```

Do not change the function name or function signature.

The Flask application automatically calls this function when analyzing a real uploaded audio file.

If the module is unavailable, raises an exception, or returns invalid data, the application falls back to the bundled sample data instead of crashing.

## Analytics Integration

The analytics module exposes:

```python
def calculate_metrics(stress_score, lap_data) -> dict:
    return {
        "avg_stress": 0.0,
        "peak_stress": 0.0,
        "avg_lap_time": 0.0,
        "best_lap_time": 0.0,
        "correlation": 0.0,
        "total_laps": 0,
    }


def create_stress_timeline() -> dict:
    return {
        "labels": [],
        "values": [],
    }


def create_stress_lap_chart() -> dict:
    return {
        "laps": [],
        "lap_times": [],
        "stress": [],
    }


def generate_insights(metrics) -> list:
    return [
        "Example insight"
    ]
```

Replace the implementation inside:

```text
analytics.py
```

Keep the same function names and signatures.

If the analytics module fails, the dashboard automatically uses the bundled sample analytics data.

## Audio Uploads

Uploaded audio files are stored temporarily in:

```text
uploads/
```

Uploaded files are intentionally excluded from Git using `.gitignore`.

**Do not commit real driver recordings, personal audio, credentials, API keys, or other sensitive data to the repository.**

## Integration Architecture

```text
                    ┌─────────────────────┐
                    │      Browser        │
                    │   Dashboard UI      │
                    └──────────┬──────────┘
                               │
                               ▼
                    ┌─────────────────────┐
                    │      Flask          │
                    │      app.py         │
                    └───────┬─────┬───────┘
                            │     │
                 ┌──────────┘     └──────────┐
                 ▼                           ▼
        ┌─────────────────┐         ┌─────────────────┐
        │   ai_engine.py  │         │  analytics.py   │
        │                 │         │                 │
        │ Audio → AI      │         │ Stress + laps   │
        │ transcript      │         │ metrics/charts  │
        │ emotion         │         │ insights        │
        │ stress          │         │                 │
        └────────┬────────┘         └────────┬────────┘
                 │                           │
                 └─────────────┬─────────────┘
                               ▼
                    ┌─────────────────────┐
                    │   Dashboard JSON    │
                    │   + visualizations  │
                    └─────────────────────┘

                         FALLBACK
                            │
                            ▼
                 static/sample_data/
                 sample_response.json
```

## Fallback Design

The application has independent fallback behavior.

### AI failure

If `ai_engine.py` fails:

```text
AI ENGINE → DEMO MODE
```

The dashboard continues using sample transcript, emotion, stress, and confidence data.

### Analytics failure

If `analytics.py` fails:

```text
ANALYTICS → DEMO MODE
```

The dashboard continues using sample metrics, charts, and insights.

### Both modules fail

The complete dashboard still works using:

```text
static/sample_data/sample_response.json
```

This makes the repository suitable for demonstrations even if individual components are still under development.

## Development Workflow

Team members can work independently on the modules.

### AI developer

Modify:

```text
ai_engine.py
```

while preserving:

```python
analyze_audio(audio_path: str)
```

### Analytics developer

Modify:

```text
analytics.py
```

while preserving:

```python
calculate_metrics(...)
create_stress_timeline(...)
create_stress_lap_chart(...)
generate_insights(...)
```

### Frontend developer

Modify:

```text
templates/index.html
static/css/style.css
static/js/app.js
```

The integration contract between the frontend and backend should remain unchanged unless the team agrees on a new API contract.

## Testing Checklist

Before pushing changes:

* [ ] `python app.py` starts without errors
* [ ] Dashboard loads at `127.0.0.1:5000`
* [ ] Sample radio clip can be analyzed
* [ ] Demo mode populates all dashboard sections
* [ ] Real audio upload works
* [ ] Non-audio files are rejected
* [ ] Stress gauge matches the returned stress score
* [ ] Stress timeline renders
* [ ] Stress vs. lap chart renders
* [ ] Lap analytics render
* [ ] At least 3 insights are displayed
* [ ] Mobile layout does not overflow
* [ ] AI module can be replaced without frontend changes
* [ ] Analytics module can be replaced without frontend changes
* [ ] Application still works when either module is unavailable
* [ ] No API keys, passwords, personal audio, or generated files are committed

## Git Workflow

After making changes:

```bash
git status
```

Review the files before committing.

Then:

```bash
git add .
git commit -m "Update Silent Co-Driver dashboard"
git push
```

Never use:

```bash
git add --force .
```

to bypass `.gitignore` unless you have verified exactly what is being added.

## Hackathon Demo

For the safest demonstration:

1. Clone the repository on the demo machine.
2. Create the virtual environment.
3. Install `requirements.txt`.
4. Start `app.py`.
5. Open the dashboard.
6. Use the sample radio clip first.
7. Demonstrate the complete dashboard.
8. If the real AI/analytics modules are available, demonstrate them afterward.

The sample-data fallback ensures that the demo does not depend entirely on external models or teammate code being available at presentation time.
