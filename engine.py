"""
TranscriberEngine — Core transcription logic.

Provides a reusable engine with load/unload/start/stop lifecycle,
used by both the standalone transcriber and the tray app.
"""

import gc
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


# ── Engine States ────────────────────────────────────────────────────────────
STATE_IDLE = "idle"              # No model loaded
STATE_LOADING = "loading"        # Model is loading
STATE_READY = "ready"            # Model loaded, not listening
STATE_LISTENING = "listening"    # Actively listening


class TranscriberEngine:
    """
    Core transcription engine with model lifecycle management.

    States:
        idle     → No model loaded (~15 MB RAM)
        loading  → Model is being loaded
        ready    → Model loaded, not listening (~1-2 GB RAM)
        listening → Actively capturing and transcribing audio
    """

    def __init__(self, on_state_change=None, on_transcription=None, on_notification=None):
        """
        Args:
            on_state_change: Callback(new_state, language) called when state changes.
            on_transcription: Callback(text, language, duration) called with transcription results.
            on_notification: Callback(title, message) called to show user notifications.
        """
        self._on_state_change = on_state_change or (lambda s, l: None)
        self._on_transcription = on_transcription or (lambda t, l, d: None)
        self._on_notification = on_notification or (lambda t, m: None)

        # State
        self._state = STATE_IDLE
        self._language = None
        self._model = None
        self._model_size = config.MODEL_SIZE
        self._output_mode = config.OUTPUT_MODE
        self._lock = threading.Lock()

        # Audio
        self._audio_queue = queue.Queue()
        self._audio_buffer = []
        self._stream = None
        self._worker_thread = None
        self._should_stop_worker = False

        # Silence / speech tracking
        self._silence_start = None
        self._has_speech = False
        self._last_speech_time = None  # For auto-stop

        # Auto-stop timer
        self._auto_stop_timer = None

        # Auto-unload timer
        self._auto_unload_timer = None

    # ── Properties ───────────────────────────────────────────────────────────

    @property
    def state(self):
        return self._state

    @property
    def language(self):
        return self._language

    @property
    def model_size(self):
        return self._model_size

    @model_size.setter
    def model_size(self, value):
        """Set model size. Only effective when model is not loaded."""
        if self._state not in (STATE_IDLE,):
            return
        self._model_size = value

    @property
    def output_mode(self):
        return self._output_mode

    @output_mode.setter
    def output_mode(self, value):
        """Set output mode. Can be changed at any time."""
        if value in ("type", "clipboard", "both"):
            self._output_mode = value

    # ── State transitions ────────────────────────────────────────────────────

    def _set_state(self, new_state, language=None):
        self._state = new_state
        self._language = language
        self._on_state_change(new_state, language)

    # ── Model lifecycle ──────────────────────────────────────────────────────

    def load_model(self, then_listen_language=None):
        """
        Load the Whisper model in a background thread.

        Args:
            then_listen_language: If provided, start listening in this language
                                  after model is loaded ("en" or "pt").
        """
        if self._state not in (STATE_IDLE,):
            return

        self._cancel_auto_unload()
        self._set_state(STATE_LOADING)
        self._on_notification("Whisper", f"Loading model '{self._model_size}', please wait...")

        def _load():
            try:
                cpu_threads = config.CPU_THREADS if config.CPU_THREADS > 0 else 0
                start = time.time()

                self._model = WhisperModel(
                    self._model_size,
                    device=config.DEVICE,
                    compute_type=config.COMPUTE_TYPE,
                    cpu_threads=cpu_threads,
                )

                elapsed = time.time() - start
                self._on_notification("Whisper", f"Model loaded in {elapsed:.1f}s ✓")
                self._set_state(STATE_READY)

                # If a language was requested, start listening immediately
                if then_listen_language:
                    self.start_listening(then_listen_language)
                else:
                    self._start_auto_unload_timer()

            except Exception as e:
                self._on_notification("Whisper Error", f"Failed to load model: {e}")
                self._model = None
                self._set_state(STATE_IDLE)

        thread = threading.Thread(target=_load, daemon=True)
        thread.start()

    def unload_model(self):
        """Unload the model and free RAM."""
        if self._state == STATE_IDLE:
            return

        # Stop listening first if active
        if self._state == STATE_LISTENING:
            self._stop_listening_internal()

        self._cancel_auto_unload()
        self._stop_worker()

        # Free the model
        self._model = None
        gc.collect()

        self._set_state(STATE_IDLE)
        self._on_notification("Whisper", "Model unloaded — RAM freed")

    # ── Listening lifecycle ──────────────────────────────────────────────────

    def start_listening(self, language):
        """Start listening in the given language ("en" or "pt")."""
        if self._state == STATE_IDLE:
            # Auto-load model, then start listening
            self.load_model(then_listen_language=language)
            return

        if self._state == STATE_LOADING:
            return  # Already loading

        if self._state == STATE_LISTENING and self._language == language:
            # Same key pressed again → stop
            self.stop_listening()
            return

        if self._state == STATE_LISTENING and self._language != language:
            # Switch language — process buffered audio first
            self._process_buffer()
            self._language = language
            lang_name = "English" if language == "en" else "Português"
            self._set_state(STATE_LISTENING, language)
            self._on_notification("Whisper", f"Switched to {lang_name}")
            self._reset_auto_stop_timer()
            return

        # STATE_READY → start listening
        self._cancel_auto_unload()
        self._ensure_audio_stream()
        self._ensure_worker()

        lang_name = "English" if language == "en" else "Português"
        self._set_state(STATE_LISTENING, language)
        self._on_notification("Whisper", f"🎙 Listening in {lang_name}")
        self._last_speech_time = time.time()
        self._reset_auto_stop_timer()

    def stop_listening(self):
        """Stop listening (keep model loaded)."""
        if self._state != STATE_LISTENING:
            return

        self._stop_listening_internal()
        self._on_notification("Whisper", "⏹ Stopped listening")
        self._set_state(STATE_READY)
        self._start_auto_unload_timer()

    def _stop_listening_internal(self):
        """Internal: stop listening without notification or state change."""
        self._cancel_auto_stop()
        # Process any remaining audio
        self._process_buffer()
        # Clear any remaining queued audio
        while not self._audio_queue.empty():
            try:
                self._audio_queue.get_nowait()
            except queue.Empty:
                break
        self._audio_buffer.clear()
        self._has_speech = False
        self._silence_start = None

    # ── Auto-stop timer ──────────────────────────────────────────────────────

    def _reset_auto_stop_timer(self):
        """Reset the auto-stop timer."""
        self._cancel_auto_stop()
        if config.AUTO_STOP_SECONDS > 0:
            self._auto_stop_timer = threading.Timer(
                config.AUTO_STOP_SECONDS, self._on_auto_stop
            )
            self._auto_stop_timer.daemon = True
            self._auto_stop_timer.start()

    def _cancel_auto_stop(self):
        if self._auto_stop_timer:
            self._auto_stop_timer.cancel()
            self._auto_stop_timer = None

    def _on_auto_stop(self):
        """Called when auto-stop timer fires."""
        if self._state == STATE_LISTENING:
            self._stop_listening_internal()
            self._on_notification("Whisper", f"Auto-stopped: no speech for {config.AUTO_STOP_SECONDS}s")
            self._set_state(STATE_READY)
            self._start_auto_unload_timer()

    # ── Auto-unload timer ────────────────────────────────────────────────────

    def _start_auto_unload_timer(self):
        """Start the auto-unload timer."""
        self._cancel_auto_unload()
        if config.AUTO_UNLOAD_MINUTES > 0:
            self._auto_unload_timer = threading.Timer(
                config.AUTO_UNLOAD_MINUTES * 60, self._on_auto_unload
            )
            self._auto_unload_timer.daemon = True
            self._auto_unload_timer.start()

    def _cancel_auto_unload(self):
        if self._auto_unload_timer:
            self._auto_unload_timer.cancel()
            self._auto_unload_timer = None

    def _on_auto_unload(self):
        """Called when auto-unload timer fires."""
        if self._state == STATE_READY:
            self.unload_model()
            self._on_notification(
                "Whisper",
                f"Model auto-unloaded after {config.AUTO_UNLOAD_MINUTES} min idle — RAM freed"
            )

    # ── Audio stream ─────────────────────────────────────────────────────────

    def _ensure_audio_stream(self):
        """Start the audio input stream if not already running."""
        if self._stream is not None:
            return

        block_size = int(config.SAMPLE_RATE * config.CHUNK_DURATION)
        self._stream = sd.InputStream(
            samplerate=config.SAMPLE_RATE,
            channels=1,
            dtype="float32",
            blocksize=block_size,
            callback=self._audio_callback,
        )
        self._stream.start()

    def _audio_callback(self, indata, frames, time_info, status):
        """Called by sounddevice for each audio chunk."""
        if status:
            pass  # Suppress warnings in tray mode
        if self._state == STATE_LISTENING:
            audio_data = indata[:, 0].copy()
            self._audio_queue.put(audio_data)

    # ── Transcription worker ─────────────────────────────────────────────────

    def _ensure_worker(self):
        """Start the transcription worker thread if not already running."""
        if self._worker_thread and self._worker_thread.is_alive():
            return

        self._should_stop_worker = False
        self._worker_thread = threading.Thread(target=self._worker_loop, daemon=True)
        self._worker_thread.start()

    def _stop_worker(self):
        """Signal the worker thread to stop."""
        self._should_stop_worker = True
        if self._stream:
            try:
                self._stream.stop()
                self._stream.close()
            except Exception:
                pass
            self._stream = None

    def _worker_loop(self):
        """Background thread that processes audio and runs transcription."""
        while not self._should_stop_worker:
            try:
                try:
                    chunk = self._audio_queue.get(timeout=0.1)
                except queue.Empty:
                    if self._state != STATE_LISTENING and len(self._audio_buffer) > 0:
                        self._process_buffer()
                    continue

                self._audio_buffer.append(chunk)

                total_samples = sum(len(c) for c in self._audio_buffer)
                max_samples = int(config.SAMPLE_RATE * config.MAX_RECORD_SECONDS)

                # Check audio energy
                energy = np.abs(chunk).mean()
                is_speech = energy > 0.01

                if is_speech:
                    self._has_speech = True
                    self._silence_start = None
                    self._last_speech_time = time.time()
                    # Reset auto-stop because we detected speech
                    self._reset_auto_stop_timer()
                else:
                    if self._silence_start is None:
                        self._silence_start = time.time()

                # Trigger transcription
                silence_elapsed = 0
                if self._silence_start is not None:
                    silence_elapsed = time.time() - self._silence_start

                if self._has_speech and (
                    (silence_elapsed >= config.SILENCE_THRESHOLD) or
                    (total_samples >= max_samples)
                ):
                    self._process_buffer()

            except Exception:
                self._audio_buffer.clear()
                self._has_speech = False
                self._silence_start = None

    def _process_buffer(self):
        """Concatenate buffered audio and transcribe it."""
        if not self._audio_buffer or not self._model:
            return

        audio = np.concatenate(self._audio_buffer)
        self._audio_buffer.clear()
        self._has_speech = False
        self._silence_start = None

        # Skip very short audio
        if len(audio) < config.SAMPLE_RATE * 0.5:
            return

        duration = len(audio) / config.SAMPLE_RATE
        language = self._language

        try:
            start = time.time()

            segments, info = self._model.transcribe(
                audio,
                language=language,
                beam_size=config.BEAM_SIZE,
                vad_filter=config.VAD_FILTER,
                vad_parameters=config.VAD_PARAMETERS,
            )

            texts = []
            for segment in segments:
                texts.append(segment.text.strip())

            elapsed = time.time() - start
            text = " ".join(texts)

            if text:
                self._output_text(text)
                self._on_transcription(text, language, duration)

        except Exception:
            pass

    def _output_text(self, text):
        """Output transcription text based on the current output mode."""
        mode = self._output_mode

        if mode in ("type", "both"):
            try:
                # Small delay to ensure key release from hotkey doesn't interfere
                time.sleep(0.05)
                keyboard.write(text)
            except Exception:
                pass

        if mode in ("clipboard", "both"):
            if HAS_PYPERCLIP:
                try:
                    pyperclip.copy(text)
                except Exception:
                    pass

    # ── Cleanup ──────────────────────────────────────────────────────────────

    def shutdown(self):
        """Clean up all resources."""
        self._cancel_auto_stop()
        self._cancel_auto_unload()

        if self._state == STATE_LISTENING:
            self._stop_listening_internal()

        self._stop_worker()

        if self._model:
            self._model = None
            gc.collect()

        self._set_state(STATE_IDLE)
