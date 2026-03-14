"""
Real-time speech transcriber using Faster-Whisper.

Controls:
  F9           → Toggle English transcription
  F10          → Toggle Brazilian Portuguese transcription
  Ctrl+Shift+Q → Quit

Requires: pip install -r requirements.txt
Run as admin (needed for global hotkeys): python transcriber.py
"""

import sys
import time
import threading
import queue
import numpy as np
import sounddevice as sd
import keyboard

try:
    import pyperclip
    HAS_PYPERCLIP = True
except ImportError:
    HAS_PYPERCLIP = False

from faster_whisper import WhisperModel

import config


# ── ANSI colors for terminal output ─────────────────────────────────────────
class Colors:
    RESET = "\033[0m"
    BOLD = "\033[1m"
    DIM = "\033[2m"
    GREEN = "\033[92m"
    CYAN = "\033[96m"
    YELLOW = "\033[93m"
    RED = "\033[91m"
    MAGENTA = "\033[95m"
    BLUE = "\033[94m"


# ── Global state ─────────────────────────────────────────────────────────────
class TranscriberState:
    def __init__(self):
        self.is_listening = False
        self.language = None          # "en" or "pt"
        self.audio_queue = queue.Queue()
        self.audio_buffer = []        # Accumulated audio chunks
        self.lock = threading.Lock()
        self.should_quit = False
        self.model = None
        self.stream = None
        self.silence_start = None     # When silence started
        self.has_speech = False       # Whether we detected speech in current buffer
        self.last_hotkey_time = 0     # Debounce: last hotkey press timestamp


state = TranscriberState()


# ── Helper functions ─────────────────────────────────────────────────────────

def print_status(msg, color=Colors.CYAN):
    """Print a status message."""
    print(f"{color}{Colors.BOLD}[STATUS]{Colors.RESET} {color}{msg}{Colors.RESET}")


def print_transcription(text, language, duration=None):
    """Print transcribed text with formatting."""
    lang_label = "🇺🇸 EN" if language == "en" else "🇧🇷 PT"
    lang_color = Colors.BLUE if language == "en" else Colors.GREEN

    duration_str = ""
    if duration and config.SHOW_TIMESTAMPS:
        duration_str = f" {Colors.DIM}({duration:.1f}s){Colors.RESET}"

    print(f"\n{lang_color}{Colors.BOLD}[{lang_label}]{Colors.RESET}{duration_str} {text}\n")

    if config.COPY_TO_CLIPBOARD and HAS_PYPERCLIP:
        try:
            pyperclip.copy(text)
        except Exception:
            pass


def load_model():
    """Load the Whisper model."""
    print_status(f"Loading model '{config.MODEL_SIZE}' ({config.COMPUTE_TYPE})...")
    print_status("This may take a moment on first run (downloading model)...")

    start = time.time()
    cpu_threads = config.CPU_THREADS if config.CPU_THREADS > 0 else 0

    model = WhisperModel(
        config.MODEL_SIZE,
        device=config.DEVICE,
        compute_type=config.COMPUTE_TYPE,
        cpu_threads=cpu_threads,
    )

    elapsed = time.time() - start
    print_status(f"Model loaded in {elapsed:.1f}s ✓", Colors.GREEN)
    return model


# ── Audio callback ───────────────────────────────────────────────────────────

def audio_callback(indata, frames, time_info, status):
    """Called by sounddevice for each audio chunk."""
    if status:
        print(f"{Colors.YELLOW}[AUDIO WARNING] {status}{Colors.RESET}", file=sys.stderr)
    if state.is_listening:
        # Convert to float32 mono and put in queue
        audio_data = indata[:, 0].copy()
        state.audio_queue.put(audio_data)


# ── Transcription worker ────────────────────────────────────────────────────

def transcription_worker():
    """Background thread that processes audio and runs transcription."""
    samples_per_chunk = int(config.SAMPLE_RATE * config.CHUNK_DURATION)
    max_samples = int(config.SAMPLE_RATE * config.MAX_RECORD_SECONDS)
    silence_samples = int(config.SAMPLE_RATE * config.SILENCE_THRESHOLD)

    while not state.should_quit:
        try:
            # Get audio chunk from queue (with timeout so we can check quit flag)
            try:
                chunk = state.audio_queue.get(timeout=0.1)
            except queue.Empty:
                # If we're not listening and have buffered audio, process it
                if not state.is_listening and len(state.audio_buffer) > 0:
                    _process_buffer()
                continue

            state.audio_buffer.append(chunk)

            # Calculate total buffered audio length
            total_samples = sum(len(c) for c in state.audio_buffer)

            # Check audio energy to detect speech/silence
            energy = np.abs(chunk).mean()
            is_speech = energy > 0.01  # Simple energy threshold

            if is_speech:
                state.has_speech = True
                state.silence_start = None
            else:
                if state.silence_start is None:
                    state.silence_start = time.time()

            # Trigger transcription if:
            # 1. We have speech and enough silence after it, OR
            # 2. Buffer is too long (max duration)
            silence_elapsed = 0
            if state.silence_start is not None:
                silence_elapsed = time.time() - state.silence_start

            if state.has_speech and (
                (silence_elapsed >= config.SILENCE_THRESHOLD) or
                (total_samples >= max_samples)
            ):
                _process_buffer()

        except Exception as e:
            print(f"{Colors.RED}[ERROR] Transcription worker: {e}{Colors.RESET}")
            state.audio_buffer.clear()
            state.has_speech = False
            state.silence_start = None


def _process_buffer():
    """Concatenate buffered audio and transcribe it."""
    if not state.audio_buffer:
        return

    # Concatenate all chunks
    audio = np.concatenate(state.audio_buffer)
    state.audio_buffer.clear()
    state.has_speech = False
    state.silence_start = None

    # Skip if audio is too short (< 0.5 seconds)
    if len(audio) < config.SAMPLE_RATE * 0.5:
        return

    duration = len(audio) / config.SAMPLE_RATE

    # Get current language setting
    language = state.language

    print(f"{Colors.DIM}  ⏳ Transcribing {duration:.1f}s of audio ({language})...{Colors.RESET}", end="", flush=True)

    try:
        start = time.time()

        segments, info = state.model.transcribe(
            audio,
            language=language,
            beam_size=config.BEAM_SIZE,
            vad_filter=config.VAD_FILTER,
            vad_parameters=config.VAD_PARAMETERS,
        )

        # Collect all segment texts
        texts = []
        for segment in segments:
            texts.append(segment.text.strip())

        elapsed = time.time() - start
        text = " ".join(texts)

        # Clear the "Transcribing..." line
        print(f"\r{' ' * 60}\r", end="", flush=True)

        if text:
            print_transcription(text, language, duration)
            rtf = elapsed / duration
            print(f"{Colors.DIM}  ⚡ Processed in {elapsed:.1f}s (RTF: {rtf:.2f}x){Colors.RESET}")
        else:
            print(f"\r{Colors.DIM}  (no speech detected){Colors.RESET}")

    except Exception as e:
        print(f"\n{Colors.RED}[ERROR] Transcription failed: {e}{Colors.RESET}")


# ── Hotkey handlers ──────────────────────────────────────────────────────────

def toggle_language(language, key_name):
    """Toggle listening for a specific language."""
    # Debounce: ignore rapid key repeats (within 0.4 seconds)
    now = time.time()
    if now - state.last_hotkey_time < 0.4:
        return
    state.last_hotkey_time = now

    if state.is_listening and state.language == language:
        # Same key pressed again → stop listening
        state.is_listening = False
        print_status(f"⏹  Stopped listening ({key_name.upper()})", Colors.YELLOW)
    else:
        # Start listening (or switch language)
        if state.is_listening:
            # Switching language → process any buffered audio first
            if state.audio_buffer:
                _process_buffer()
            lang_name = "English" if language == "en" else "Português"
            print_status(f"🔄 Switched to {lang_name} ({key_name.upper()})", Colors.MAGENTA)
        else:
            lang_name = "English" if language == "en" else "Português"
            print_status(f"🎙  Listening in {lang_name} ({key_name.upper()})", Colors.GREEN)

        state.language = language
        state.is_listening = True


def on_quit():
    """Handle quit hotkey."""
    state.should_quit = True
    state.is_listening = False
    print_status("Shutting down...", Colors.YELLOW)


# ── Main ─────────────────────────────────────────────────────────────────────

def main():
    print(f"""
{Colors.BOLD}{Colors.CYAN}╔══════════════════════════════════════════════════════════╗
║          🎤  Whisper Real-Time Transcriber  🎤           ║
╠══════════════════════════════════════════════════════════╣
║                                                          ║
║   F9   →  Toggle English transcription                   ║
║   F10  →  Toggle Portuguese transcription                ║
║   Ctrl+Shift+Q → Quit                                   ║
║                                                          ║
╚══════════════════════════════════════════════════════════╝{Colors.RESET}
""")

    # Load model
    state.model = load_model()

    # List available audio devices
    print_status("Audio devices:")
    devices = sd.query_devices()
    default_input = sd.default.device[0]
    for i, dev in enumerate(devices):
        if dev['max_input_channels'] > 0:
            marker = " ← DEFAULT" if i == default_input else ""
            print(f"  {Colors.DIM}[{i}] {dev['name']} ({dev['max_input_channels']}ch){marker}{Colors.RESET}")
    print()

    # Start audio stream
    block_size = int(config.SAMPLE_RATE * config.CHUNK_DURATION)
    state.stream = sd.InputStream(
        samplerate=config.SAMPLE_RATE,
        channels=1,
        dtype="float32",
        blocksize=block_size,
        callback=audio_callback,
    )
    state.stream.start()
    print_status("Audio stream started ✓", Colors.GREEN)

    # Start transcription worker thread
    worker = threading.Thread(target=transcription_worker, daemon=True)
    worker.start()

    # Register hotkeys
    keyboard.on_press_key(config.HOTKEY_ENGLISH, lambda _: toggle_language("en", config.HOTKEY_ENGLISH))
    keyboard.on_press_key(config.HOTKEY_PORTUGUESE, lambda _: toggle_language("pt", config.HOTKEY_PORTUGUESE))
    keyboard.on_press_key(config.HOTKEY_QUIT, lambda _: on_quit())

    print_status("Ready! Press F9 (English) or F10 (Português) to start.", Colors.GREEN)
    print()

    # Main loop
    try:
        while not state.should_quit:
            time.sleep(0.1)
    except KeyboardInterrupt:
        pass
    finally:
        state.should_quit = True
        state.is_listening = False

        if state.stream:
            state.stream.stop()
            state.stream.close()

        keyboard.unhook_all()
        print_status("Goodbye! 👋", Colors.CYAN)


if __name__ == "__main__":
    main()
