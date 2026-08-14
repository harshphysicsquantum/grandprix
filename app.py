"""
Silent Co-Driver — Flask backend
=================================
Owns: routing, wiring the frontend to ai_engine.py / analytics.py, and
demo/fallback mode so the dashboard works even if teammates' modules
aren't ready yet.

Does NOT own: any AI or analytics logic. All "smart" numbers here come
from function calls into ai_engine.py / analytics.py (or their stubs).
"""

import json
import os
import traceback

from flask import Flask, jsonify, render_template, request

# --------------------------------------------------------------------------
# INTEGRATION POINT #1 — AI module (Teammate 3)
# --------------------------------------------------------------------------
# analyze_audio(path) -> {"transcript", "emotion", "stress_score", "confidence"}
try:
    from ai_engine import analyze_audio
    AI_MODULE_LOADED = True
except Exception:
    AI_MODULE_LOADED = False

# --------------------------------------------------------------------------
# INTEGRATION POINT #2 — Analytics module (Teammate 1)
# --------------------------------------------------------------------------
# Real contract (pandas/CSV based, not the original placeholder contract):
#   load_data(path) -> DataFrame
#   clean_data(df) -> DataFrame
#   calculate_metrics(df) -> {"average_stress","peak_stress","average_lap_time","most_stressful_lap"}
#   calculate_correlation(df) -> float
#   calculate_stress_by_lap(df) -> DataFrame[lap, average_stress, average_lap_time]
#   generate_insights(df) -> list[str]
# The chart-building functions (create_stress_timeline / create_stress_lap_chart /
# create_stress_by_lap_chart) return Plotly Figure objects for local viewing —
# not JSON-serializable for this app, so we don't call them directly. Instead
# _run_real_analytics() below derives the same data straight from the
# cleaned DataFrame using the teammate's own calculation functions.
try:
    from analytics import (
        load_data,
        clean_data,
        calculate_metrics as _real_calculate_metrics,
        calculate_correlation,
        calculate_stress_by_lap,
        generate_insights as _real_generate_insights,
    )
    ANALYTICS_MODULE_LOADED = True
except Exception:
    ANALYTICS_MODULE_LOADED = False

app = Flask(__name__)

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
UPLOAD_FOLDER = os.path.join(BASE_DIR, "uploads")
SAMPLE_DATA_PATH = os.path.join(BASE_DIR, "sample_data", "sample_result.json")
SAMPLE_CSV_PATH = os.path.join(BASE_DIR, "sample_data", "sample_data.csv")
os.makedirs(UPLOAD_FOLDER, exist_ok=True)

app.config["UPLOAD_FOLDER"] = UPLOAD_FOLDER
app.config["MAX_CONTENT_LENGTH"] = 50 * 1024 * 1024  # 50MB

ALLOWED_EXTENSIONS = {"mp3", "wav", "m4a", "ogg", "webm"}


def _allowed_file(filename: str) -> bool:
    return "." in filename and filename.rsplit(".", 1)[1].lower() in ALLOWED_EXTENSIONS


def _load_sample_data() -> dict:
    # Check if the file actually exists
    if os.path.exists(SAMPLE_DATA_PATH):
        try:
            with open(SAMPLE_DATA_PATH, "r") as f:
                return json.load(f)
        except Exception as e:
            print(f"Error reading {SAMPLE_DATA_PATH}: {e}")

    # Fallback dummy JSON data if file is missing or corrupted
    return {
        "status": "success",
        "transcription": "Why are we on Hard tires? Check the gap behind!",
        "stress_score": 78,
        "sentiment": "Frustrated",
        "insights": [
            "Driver expressing concern over tire strategy",
            "Peak stress detected on sector 2"
        ]
    }

def _run_real_analytics():
    """
    Adapter: bridges the real analytics.py (pandas/CSV based) contract to
    the plain-JSON shape the dashboard frontend expects. Raises on any
    problem so the caller can fall back to sample_result.json.
    """
    df = load_data(SAMPLE_CSV_PATH)
    df = clean_data(df)
    if df.empty:
        raise ValueError("No valid rows remained in sample_data.csv after cleaning")

    raw_metrics = _real_calculate_metrics(df)
    correlation = calculate_correlation(df)

    metrics = {
        "avg_stress": float(raw_metrics["average_stress"]),
        "peak_stress": float(raw_metrics["peak_stress"]),
        "avg_lap_time": float(raw_metrics["average_lap_time"]),
        "best_lap_time": round(float(df["lap_time"].min()), 2),
        "correlation": float(correlation) if correlation is not None else None,
        "total_laps": int(df["lap"].nunique()),
    }

    timeline = {
        "labels": df["timestamp"].astype(str).tolist(),
        "values": [round(float(v), 3) for v in df["stress_score"].tolist()],
    }

    by_lap = calculate_stress_by_lap(df)  # columns: lap, average_stress, average_lap_time
    stress_vs_lap = {
        "laps": [int(v) for v in by_lap["lap"].tolist()],
        "lap_times": [round(float(v), 2) for v in by_lap["average_lap_time"].tolist()],
        "stress": [round(float(v), 3) for v in by_lap["average_stress"].tolist()],
    }

    insights = _real_generate_insights(df)
    if not isinstance(insights, list):
        raise ValueError("generate_insights() must return a list")

    return metrics, timeline, stress_vs_lap, insights


@app.route("/")
def landing():
    return render_template("landing.html")


@app.route("/dashboard")
def index():
    return render_template(
        "index.html",
        ai_loaded=AI_MODULE_LOADED,
        analytics_loaded=ANALYTICS_MODULE_LOADED,
    )


@app.route("/api/status")
def status():
    """Lets the frontend show a small badge: real module vs demo/fallback mode."""
    return jsonify(
        {
            "ai_module_loaded": AI_MODULE_LOADED,
            "analytics_module_loaded": ANALYTICS_MODULE_LOADED,
        }
    )


@app.route("/api/analyze", methods=["POST"])
def analyze():
    audio_url = None

    # ---- 1. Handle Upload ----
    if "audio" in request.files and request.files["audio"].filename:
        file = request.files["audio"]
        if not _allowed_file(file.filename):
            return jsonify({"error": "Unsupported file type."}), 400
        save_path = os.path.join(app.config["UPLOAD_FOLDER"], file.filename)
        file.save(save_path)
        audio_url = f"/uploads/{file.filename}"
    else:
        save_path = None

    # ---- 2. AI Analysis ----
    ai_result = None
    used_fallback_ai = False
    if AI_MODULE_LOADED and save_path:
        try:
            result = analyze_audio(save_path)
            required = {"transcript", "emotion", "stress_score", "confidence"}
            if not isinstance(result, dict) or not required.issubset(result.keys()):
                raise ValueError(f"analyze_audio() missing keys: {sorted(required)}")
            ai_result = result
            if result.get("mode") != "REAL":
                used_fallback_ai = True
        except Exception:
            traceback.print_exc()
            ai_result = None

    if ai_result is None:
        used_fallback_ai = True
        sample = _load_sample_data()
        ai_result = {
            "transcript": sample.get("transcript", ""),
            "emotion": sample.get("emotion", "neutral"),
            "stress_score": sample.get("stress_score", 0.5),
            "confidence": sample.get("confidence", 0.5),
        }

    # ---- 3. Analytics ----
    used_fallback_analytics = False
    try:
        if ANALYTICS_MODULE_LOADED:
            metrics, timeline, stress_vs_lap, insights = _run_real_analytics()
        else:
            raise RuntimeError("analytics module not loaded")
    except Exception:
        traceback.print_exc()
        used_fallback_analytics = True
        sample = _load_sample_data()
        metrics = sample.get("metrics", {})
        timeline = sample.get("stress_timeline", [])
        stress_vs_lap = sample.get("stress_vs_lap", {})
        insights = sample.get("insights", [])

    # =========================================================================
    # DYNAMIC OVERRIDE: Bind Real AI Audio Output to Analytics Matrix
    # =========================================================================
    real_stress = float(ai_result["stress_score"])
    
    # 1. Update Metrics Dict with exact key names JS expects
    metrics["avg_stress"] = round(real_stress, 2)
    metrics["current_stress"] = round(real_stress * 100, 1)
    metrics["driver_emotion"] = str(ai_result["emotion"]).capitalize()
    metrics["confidence"] = round(float(ai_result["confidence"]), 2)

    # 2. Peak Stress logic (agar real stress sample peak se high ho)
    current_peak = metrics.get("peak_stress", 0)
    metrics["peak_stress"] = max(round(real_stress, 2), float(current_peak if current_peak else 0))

    # 3. Add AI Live Insight
    dynamic_insight = f"Live Telemetry: Driver Emotion '{metrics['driver_emotion']}' detected with Stress Index {real_stress:.2f}."
    if dynamic_insight not in insights:
        insights.insert(0, dynamic_insight)

    return jsonify(
        {
            "audio_url": audio_url,
            "transcript": ai_result["transcript"],
            "emotion": ai_result["emotion"],
            "stress_score": ai_result["stress_score"],
            "confidence": ai_result["confidence"],
            "metrics": metrics,
            "stress_timeline": timeline,
            "stress_vs_lap": stress_vs_lap,
            "avg_stress_by_lap": {
                "laps": stress_vs_lap.get("laps", []) if isinstance(stress_vs_lap, dict) else [],
                "values": stress_vs_lap.get("stress", []) if isinstance(stress_vs_lap, dict) else [],
            },
            "insights": insights,
            "fallback": {
                "ai": used_fallback_ai,
                "analytics": used_fallback_analytics,
            },
        }
    )


@app.route("/uploads/<path:filename>")
def uploaded_file(filename):
    from flask import send_from_directory
    return send_from_directory(app.config["UPLOAD_FOLDER"], filename)


if __name__ == "__main__":
    print("=" * 60)
    print("SILENT CO-DRIVER — starting dev server")
    print(f"AI module loaded (ai_engine.py):        {AI_MODULE_LOADED}")
    print(f"Analytics module loaded (analytics.py):  {ANALYTICS_MODULE_LOADED}")
    print("Open http://127.0.0.1:5000 in your browser")
    print("=" * 60)
    app.run(debug=True, port=5000)
