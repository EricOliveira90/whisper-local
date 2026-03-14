"""
Configuration for the Whisper real-time transcriber.
Adjust these settings to tune performance and behavior.
"""

# ── Model Settings ──────────────────────────────────────────────────────────
# Available models in tray menu: tiny, base, small, large-v3-turbo
# Default model (used on first launch, then saved to settings.json)
MODEL_SIZE = "large-v3-turbo"

# Compute type for CPU inference:
#   "int8" → fastest on CPU (recommended)
#   "float32" → highest precision but slower
COMPUTE_TYPE = "int8"

# Device: "cpu" or "cuda" (GPU)
DEVICE = "cpu"

# Number of CPU threads (0 = auto-detect)
CPU_THREADS = 0

# ── Hotkey Settings ─────────────────────────────────────────────────────────
# F9  → Toggle English transcription
# F10 → Toggle Brazilian Portuguese transcription
HOTKEY_ENGLISH = "f9"
HOTKEY_PORTUGUESE = "f10"

# Key to quit the application (use a combo to avoid accidental exits)
HOTKEY_QUIT = "ctrl+shift+q"

# ── Audio Settings ──────────────────────────────────────────────────────────
# Sample rate in Hz (16000 is what Whisper expects)
SAMPLE_RATE = 16000

# Audio chunk duration in seconds (how often we collect audio)
CHUNK_DURATION = 0.5

# ── Transcription Settings ──────────────────────────────────────────────────
# Silence duration (seconds) to trigger transcription of accumulated audio
SILENCE_THRESHOLD = 1.5

# Maximum recording duration (seconds) before forcing transcription
MAX_RECORD_SECONDS = 30

# Beam size: higher = more accurate but slower (1 = greedy, fastest)
BEAM_SIZE = 5

# VAD filter: use Silero VAD to filter non-speech segments
VAD_FILTER = True

# VAD parameters
VAD_PARAMETERS = {
    "min_silence_duration_ms": 500,   # Min silence to split speech segments
    "speech_pad_ms": 200,             # Padding around speech segments
    "threshold": 0.5,                 # VAD probability threshold
}

# ── Output Settings ─────────────────────────────────────────────────────────
# Output mode (default, can be changed from tray menu):
#   "type"      → Type into the active/focused text field (like dictation)
#   "clipboard" → Copy to clipboard only
#   "both"      → Type into active field AND copy to clipboard
OUTPUT_MODE = "type"

# Show timestamps in console output (only relevant for standalone mode)
SHOW_TIMESTAMPS = False

# Copy transcription to clipboard (only relevant for standalone mode)
COPY_TO_CLIPBOARD = False

# ── Tray App Settings ──────────────────────────────────────────────────────
# Auto-stop listening after this many seconds of silence (0 = disabled)
AUTO_STOP_SECONDS = 30

# Auto-unload model after this many minutes of not listening (0 = disabled)
AUTO_UNLOAD_MINUTES = 10

# ── Model Options (for tray menu) ──────────────────────────────────────────
# Models available in the tray menu with display labels
MODEL_OPTIONS = {
    "Tiny":  "tiny",
    "Base":  "base",
    "Small": "small",
    "Turbo": "large-v3-turbo",
}
