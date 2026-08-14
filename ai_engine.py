"""
Silent Co-Driver — AI Engine
============================
Responsible for: Speech-to-Text, Speech Emotion Recognition, Stress Scoring
Author: AI + Cybersecurity module

MODES:
  - REAL AI MODE: Uses Whisper (STT) + HuggingFace SER model
  - DEMO/FALLBACK MODE: Returns hardcoded sample output if models fail

SECURITY: File validation, size limits, temp-file cleanup, no hardcoded secrets.
PRIVACY: Audio is processed locally and never stored permanently.

Integration:
    from ai_engine import analyze_audio
    result = analyze_audio("path/to/audio.wav")
    # Returns: {"transcript": "...", "emotion": "...", "stress_score": 0.81, "confidence": 0.78}
"""

import os
import shutil
import uuid
import logging
from pathlib import Path
from dotenv import load_dotenv

# ── Load environment variables ──────────────────────────────────────────────
load_dotenv()

# ── Logging ─────────────────────────────────────────────────────────────────
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s"
)
log = logging.getLogger("ai_engine")

# ── Constants (configurable via .env) ───────────────────────────────────────
MAX_FILE_SIZE_MB = int(os.getenv("MAX_FILE_SIZE_MB", 25))
ALLOWED_EXTENSIONS = {".wav", ".mp3", ".m4a", ".ogg", ".flac", ".webm"}
TEMP_DIR = Path(os.getenv("TEMP_AUDIO_DIR", "temp_audio"))
WHISPER_MODEL_SIZE = os.getenv("WHISPER_MODEL", "base")         # tiny/base/small
SER_MODEL_ID = os.getenv(
    "SER_MODEL_ID",
    "ehcalabres/wav2vec2-lg-xlsr-en-speech-emotion-recognition"  # pretrained HF model
)
DEMO_MODE = os.getenv("DEMO_MODE", "false").lower() == "true"   # force demo via .env

# ── Stress mapping: emotion label → base stress weight ──────────────────────
# These are heuristic proxies — NOT clinical/medical stress diagnosis.
STRESS_WEIGHTS = {
    "angry":     0.90,
    "anger":     0.90,
    "fear":      0.85,
    "fearful":   0.85,
    "disgust":   0.75,
    "surprised": 0.60,
    "surprise":  0.60,
    "sad":       0.55,
    "sadness":   0.55,
    "neutral":   0.25,
    "calm":      0.15,
    "happy":     0.10,
    "happiness": 0.10,
}

# ── Demo / Fallback output ───────────────────────────────────────────────────
DEMO_OUTPUT = {
    "transcript":   "The tyres are losing grip on the exit, I need more downforce.",
    "emotion":      "angry",
    "stress_score": 0.81,
    "confidence":   0.78,
    "mode":         "DEMO",
    "privacy_note": (
        "Audio is processed locally and discarded immediately. "
        "No data is stored or transmitted externally."
    ),
}

# ── Model globals (lazy-loaded once) ────────────────────────────────────────
_whisper_model = None
_ser_pipeline = None
_models_loaded = False
_models_attempted = False


# ════════════════════════════════════════════════════════════════════════════
# SECTION 1 — SECURITY & VALIDATION
# ════════════════════════════════════════════════════════════════════════════

class AudioValidationError(ValueError):
    """Raised when an audio file fails security or format validation."""
    pass


def _validate_audio_file(audio_path: str) -> Path:
    """
    Security checks before any processing:
      1. Path exists
      2. Extension is in the allowed whitelist
      3. File size is within the limit
      4. Basic magic-byte check (WAV/MP3 headers)

    Returns a resolved Path on success; raises AudioValidationError on failure.
    """
    path = Path(audio_path).resolve()

    # 1. Existence
    if not path.exists():
        raise AudioValidationError(f"File not found: {path}")
    if not path.is_file():
        raise AudioValidationError(f"Path is not a file: {path}")

    # 2. Extension whitelist (case-insensitive)
    ext = path.suffix.lower()
    if ext not in ALLOWED_EXTENSIONS:
        raise AudioValidationError(
            f"Unsupported file type '{ext}'. Allowed: {ALLOWED_EXTENSIONS}"
        )

    # 3. File size
    size_mb = path.stat().st_size / (1024 * 1024)
    if size_mb > MAX_FILE_SIZE_MB:
        raise AudioValidationError(
            f"File too large ({size_mb:.1f} MB). Maximum allowed: {MAX_FILE_SIZE_MB} MB"
        )
    if path.stat().st_size == 0:
        raise AudioValidationError("File is empty.")

    # 4. Basic magic-byte validation
    with open(path, "rb") as f:
        header = f.read(12)

    is_wav  = header[:4] == b"RIFF" and header[8:12] == b"WAVE"
    is_mp3  = header[:3] == b"\xff\xfb" or header[:3] == b"ID3"
    is_ogg  = header[:4] == b"OggS"
    is_flac = header[:4] == b"fLaC"
    is_m4a  = header[4:8] in (b"ftyp", b"moov", b"mdat")  # MP4/M4A container

    if ext == ".wav" and not is_wav:
        raise AudioValidationError("File claims to be WAV but header is invalid.")
    if ext == ".mp3" and not is_mp3:
        log.warning("MP3 header check inconclusive — proceeding with caution.")
    # OGG/FLAC/M4A/WEBM: header checks are advisory; pipeline will catch actual errors

    log.info(f"✅ Validation passed: {path.name} ({size_mb:.2f} MB)")
    return path


def _make_temp_copy(validated_path: Path) -> Path:
    """
    Copy the validated audio file to a controlled temp directory with a
    UUID filename to avoid path-traversal attacks and filename conflicts.
    Returns the temp file path.
    """
    TEMP_DIR.mkdir(parents=True, exist_ok=True)
    ext = validated_path.suffix.lower()
    temp_name = f"{uuid.uuid4().hex}{ext}"
    temp_path = TEMP_DIR / temp_name
    shutil.copy2(validated_path, temp_path)
    log.info(f"Temp copy created: {temp_path}")
    return temp_path


def _delete_temp_file(temp_path: Path):
    """Securely delete the temporary audio file after processing."""
    try:
        if temp_path.exists():
            temp_path.unlink()
            log.info(f"Temp file deleted: {temp_path}")
    except Exception as e:
        log.warning(f"Could not delete temp file {temp_path}: {e}")


# ════════════════════════════════════════════════════════════════════════════
# SECTION 2 — MODEL LOADING (lazy, once)
# ════════════════════════════════════════════════════════════════════════════

def _load_models() -> bool:
    """
    Load Whisper (STT) and the HuggingFace SER pipeline.
    Called once on first real-AI request.
    Returns True if both models loaded; False triggers fallback mode.
    """
    global _whisper_model, _ser_pipeline, _models_loaded, _models_attempted
    if _models_attempted:
        return _models_loaded
    _models_attempted = True

    try:
        log.info("Loading Whisper model (this may take a moment on first run)…")
        import whisper
        _whisper_model = whisper.load_model(WHISPER_MODEL_SIZE)
        log.info(f"✅ Whisper '{WHISPER_MODEL_SIZE}' loaded.")
    except Exception as e:
        log.error(f"❌ Failed to load Whisper: {e}")
        _models_loaded = False
        return False

    try:
        log.info("Loading Speech Emotion Recognition model from HuggingFace…")
        from transformers import pipeline as hf_pipeline
        _ser_pipeline = hf_pipeline(
            "audio-classification",
            model=SER_MODEL_ID,
            top_k=None,          # return all emotion scores
        )
        log.info(f"✅ SER model '{SER_MODEL_ID}' loaded.")
    except Exception as e:
        log.error(f"❌ Failed to load SER model: {e}")
        _models_loaded = False
        return False

    _models_loaded = True
    return True


# ════════════════════════════════════════════════════════════════════════════
# SECTION 3 — CORE AI FUNCTIONS
# ════════════════════════════════════════════════════════════════════════════

def transcribe_audio(audio_path: str) -> dict:
    """
    Convert driver audio to text using OpenAI Whisper.

    Args:
        audio_path: Path to the audio file.

    Returns:
        {"transcript": str, "mode": "REAL" | "DEMO"}

    Falls back to demo output if model is unavailable.
    """
    if DEMO_MODE or not _load_models():
        log.warning("DEMO MODE — returning sample transcript.")
        return {"transcript": DEMO_OUTPUT["transcript"], "mode": "DEMO"}

    validated = _validate_audio_file(audio_path)
    temp_path = _make_temp_copy(validated)
    try:
        log.info("Running Whisper transcription…")
        result = _whisper_model.transcribe(
            str(temp_path),
            language="en",
            initial_prompt=(
                "Formula 1 team radio. Driver and race engineer discussing "
                "tyres, grip, downforce, degradation, brakes, fuel, pit stop, "
                "box box, undercut, overcut, DRS, understeer, oversteer."
            ),
            condition_on_previous_text=False,
            temperature=0,
        )
        transcript = result.get("text", "").strip()
        log.info(f"Transcript: {transcript[:80]}…" if len(transcript) > 80 else f"Transcript: {transcript}")
        return {"transcript": transcript, "mode": "REAL"}
    except Exception as e:
        log.error(f"Transcription failed: {e}")
        return {"transcript": DEMO_OUTPUT["transcript"], "mode": "DEMO"}
    finally:
        _delete_temp_file(temp_path)


def detect_emotion(audio_path: str) -> dict:
    """
    Run pretrained Speech Emotion Recognition on driver audio.
    Converts the top emotion label into a stress proxy score.

    Args:
        audio_path: Path to the audio file.

    Returns:
        {
            "emotion":      str,   # dominant emotion label
            "stress_score": float, # 0.0–1.0 stress proxy (heuristic, NOT medical)
            "confidence":   float, # model confidence in dominant emotion
            "mode":         str,   # "REAL" or "DEMO"
        }
    """
    if DEMO_MODE or not _load_models():
        log.warning("DEMO MODE — returning sample emotion.")
        return {
            "emotion":      DEMO_OUTPUT["emotion"],
            "stress_score": DEMO_OUTPUT["stress_score"],
            "confidence":   DEMO_OUTPUT["confidence"],
            "mode":         "DEMO",
        }

    validated = _validate_audio_file(audio_path)
    temp_path = _make_temp_copy(validated)
    try:
        log.info("Running Speech Emotion Recognition…")
        predictions = _ser_pipeline(str(temp_path))

        # predictions is a list of {"label": ..., "score": ...} sorted by score desc
        if not predictions:
            raise ValueError("SER model returned empty predictions.")

        top = predictions[0]
        emotion_label = top["label"].lower()
        confidence = round(float(top["score"]), 4)

        # Derive stress score from emotion weight, modulated by confidence
        base_weight = STRESS_WEIGHTS.get(emotion_label, 0.40)
        # Weighted blend: 80% emotion-type weight + 20% confidence influence
        stress_score = round(base_weight * 0.80 + confidence * 0.20, 4)
        stress_score = max(0.0, min(1.0, stress_score))  # clamp to [0, 1]

        log.info(
            f"Emotion: {emotion_label} | Confidence: {confidence:.2f} | "
            f"Stress Proxy: {stress_score:.2f}"
        )
        return {
            "emotion":      emotion_label,
            "stress_score": stress_score,
            "confidence":   confidence,
            "mode":         "REAL",
        }

    except Exception as e:
        log.error(f"Emotion detection failed: {e}")
        return {
            "emotion":      DEMO_OUTPUT["emotion"],
            "stress_score": DEMO_OUTPUT["stress_score"],
            "confidence":   DEMO_OUTPUT["confidence"],
            "mode":         "DEMO",
        }
    finally:
        _delete_temp_file(temp_path)


def analyze_audio(audio_path: str) -> dict:
    """
    Master function — runs full Silent Co-Driver pipeline:
      1. Validates audio (security)
      2. Speech-to-Text via Whisper
      3. Speech Emotion Recognition via HuggingFace model
      4. Computes stress proxy score

    This is the ONLY function the web developer needs to call.

    Args:
        audio_path: Path to an audio file (.wav, .mp3, .m4a, .ogg, .flac, .webm)

    Returns:
        {
            "transcript":   str,   # what the driver said
            "emotion":      str,   # dominant emotion (e.g. "angry", "neutral")
            "stress_score": float, # 0.0 (calm) → 1.0 (high stress proxy)
            "confidence":   float, # model confidence (0.0–1.0)
            "mode":         str,   # "REAL" or "DEMO"
            "privacy_note": str,   # privacy statement for UI display
        }
    """
    privacy_note = (
        "Audio is processed locally and deleted immediately after analysis. "
        "No audio data is stored or transmitted to external servers."
    )

    # ── Force DEMO mode if flag is set ──────────────────────────────────────
    if DEMO_MODE:
        log.warning("⚠️  DEMO MODE active (set via DEMO_MODE=true in .env)")
        return {**DEMO_OUTPUT, "privacy_note": privacy_note}

    # ── Validate file once; both STT and SER use validated temp copies ───────
    try:
        validated = _validate_audio_file(audio_path)
    except AudioValidationError as e:
        log.error(f"Validation failed: {e}")
        return {
            "error":        str(e),
            "transcript":   "",
            "emotion":      "unknown",
            "stress_score": 0.0,
            "confidence":   0.0,
            "mode":         "ERROR",
            "privacy_note": privacy_note,
        }

    # ── Load models (fails gracefully → DEMO) ───────────────────────────────
    models_ok = _load_models()
    if not models_ok:
        log.warning("Models unavailable — switching to DEMO mode.")
        return {**DEMO_OUTPUT, "privacy_note": privacy_note}

    # ── STT — Speech to Text ─────────────────────────────────────────────────
    stt_temp = _make_temp_copy(validated)
    transcript = DEMO_OUTPUT["transcript"]
    stt_ok = False
    try:
        log.info("Step 1/2 — Whisper STT…")
        raw = _whisper_model.transcribe(
            str(stt_temp),
            language="en",
            initial_prompt=(
                "Formula 1 team radio. Driver and race engineer discussing "
                "tyres, grip, downforce, degradation, brakes, fuel, pit stop, "
                "box box, undercut, overcut, DRS, understeer, oversteer."
            ),
            condition_on_previous_text=False,
            temperature=0,
        )
        heard = raw.get("text", "").strip()
        if heard:
            transcript = heard
            stt_ok = True
        else:
            log.warning("STT returned empty text — no speech detected, using demo transcript.")
    except Exception as e:
        log.error(f"STT failed: {e}")
    finally:
        _delete_temp_file(stt_temp)

    # ── SER — Speech Emotion Recognition ─────────────────────────────────────
    ser_temp = _make_temp_copy(validated)
    emotion      = DEMO_OUTPUT["emotion"]
    stress_score = DEMO_OUTPUT["stress_score"]
    confidence   = DEMO_OUTPUT["confidence"]
    ser_ok = False
    try:
        log.info("Step 2/2 — Emotion Recognition…")
        predictions = _ser_pipeline(str(ser_temp))
        if predictions:
            top = predictions[0]
            emotion    = top["label"].lower()
            confidence = round(float(top["score"]), 4)
            base_w     = STRESS_WEIGHTS.get(emotion, 0.40)
            stress_score = round(max(0.0, min(1.0, base_w * 0.80 + confidence * 0.20)), 4)
            ser_ok = True
        else:
            log.warning("SER returned no predictions.")
    except Exception as e:
        log.error(f"SER failed: {e}")
    finally:
        _delete_temp_file(ser_temp)

    # Only claim REAL if both steps actually produced real output. Either
    # step silently degrading to the demo value should surface here instead
    # of being reported as a live result.
    mode = "REAL" if (stt_ok and ser_ok) else "DEMO"

    result = {
        "transcript":   transcript,
        "emotion":      emotion,
        "stress_score": stress_score,
        "confidence":   confidence,
        "mode":         mode,
        "privacy_note": privacy_note,
    }
    log.info(f"✅ Analysis complete: {result}")
    return result


# ════════════════════════════════════════════════════════════════════════════
# SECTION 4 — QUICK SELF-TEST (run directly: python ai_engine.py)
# ════════════════════════════════════════════════════════════════════════════

if __name__ == "__main__":
    import sys
    import json

    print("\n" + "="*60)
    print("  Silent Co-Driver — AI Engine Self-Test")
    print("="*60 + "\n")

    audio_file = sys.argv[1] if len(sys.argv) > 1 else None

    if audio_file:
        print(f"Testing with file: {audio_file}\n")
        output = analyze_audio(audio_file)
    else:
        print("No audio file provided — running DEMO MODE test.\n")
        # Force demo for self-test without a file
        output = {**DEMO_OUTPUT, "privacy_note": (
            "Audio is processed locally and deleted immediately after analysis. "
            "No audio data is stored or transmitted to external servers."
        )}

    print("Result:")
    print(json.dumps(output, indent=2))
    print("\n" + "="*60)
    print("  Integration check:")
    print("  from ai_engine import analyze_audio")
    print("  result = analyze_audio('your_audio.wav')")
    print("="*60 + "\n")
