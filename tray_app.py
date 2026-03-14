"""
Whisper Local — System Tray Application.

Provides a system tray icon for easy start/stop of the transcriber,
model load/unload, and configuration (model size, output mode).

Launch:  python tray_app.py
Silent:  pythonw tray_app.py  (no console window)
"""

import json
import os
import threading

import keyboard
import pystray
from PIL import Image, ImageDraw
from plyer import notification

import config
from engine import TranscriberEngine, STATE_IDLE, STATE_LOADING, STATE_READY, STATE_LISTENING
from startup import is_startup_enabled, set_startup


# ── Settings persistence ────────────────────────────────────────────────────
SETTINGS_FILE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "settings.json")

DEFAULT_SETTINGS = {
    "model": config.MODEL_SIZE,
    "output_mode": config.OUTPUT_MODE,
}


def load_settings():
    """Load user settings from settings.json, falling back to defaults."""
    settings = dict(DEFAULT_SETTINGS)
    try:
        if os.path.exists(SETTINGS_FILE):
            with open(SETTINGS_FILE, "r") as f:
                saved = json.load(f)
            # Validate before applying — reject unknown/corrupt values
            valid_models = set(config.MODEL_OPTIONS.values())
            if saved.get("model") in valid_models:
                settings["model"] = saved["model"]
            if saved.get("output_mode") in ("type", "clipboard", "both"):
                settings["output_mode"] = saved["output_mode"]
    except Exception:
        pass
    return settings


def save_settings(settings):
    """Save user settings to settings.json."""
    try:
        with open(SETTINGS_FILE, "w") as f:
            json.dump(settings, f, indent=2)
    except Exception:
        pass


# ── Icon generation ──────────────────────────────────────────────────────────

ICON_SIZE = 64

def _create_icon(fill_color, outline_color=None, text=None):
    """Create a simple circular icon with optional text overlay."""
    img = Image.new("RGBA", (ICON_SIZE, ICON_SIZE), (0, 0, 0, 0))
    draw = ImageDraw.Draw(img)

    # Draw filled circle
    margin = 4
    draw.ellipse(
        [margin, margin, ICON_SIZE - margin, ICON_SIZE - margin],
        fill=fill_color,
        outline=outline_color or fill_color,
        width=2,
    )

    # Draw microphone-like symbol (simple vertical line + base)
    cx, cy = ICON_SIZE // 2, ICON_SIZE // 2
    mic_color = (255, 255, 255, 220)

    # Mic body (vertical oval)
    draw.ellipse(
        [cx - 6, cy - 14, cx + 6, cy + 2],
        fill=mic_color,
    )
    # Mic stand
    draw.line([(cx, cy + 2), (cx, cy + 10)], fill=mic_color, width=2)
    # Mic base
    draw.line([(cx - 6, cy + 10), (cx + 6, cy + 10)], fill=mic_color, width=2)
    # Arc around mic
    draw.arc(
        [cx - 10, cy - 8, cx + 10, cy + 6],
        start=0, end=180,
        fill=mic_color, width=2,
    )

    return img


def icon_idle():
    """Gray icon — idle, no model loaded."""
    return _create_icon((120, 120, 120, 255))


def icon_loading():
    """Yellow icon — model is loading."""
    return _create_icon((230, 180, 30, 255))


def icon_ready():
    """Dark blue icon — model loaded, not listening."""
    return _create_icon((40, 80, 160, 255))


def icon_listening_en():
    """Bright blue icon — listening in English."""
    return _create_icon((30, 130, 255, 255))


def icon_listening_pt():
    """Green icon — listening in Portuguese."""
    return _create_icon((30, 180, 60, 255))


# ── Tray Application ────────────────────────────────────────────────────────

class WhisperTrayApp:
    """System tray application for Whisper Local transcriber."""

    def __init__(self):
        self.settings = load_settings()
        self.engine = TranscriberEngine(
            on_state_change=self._on_state_change,
            on_transcription=self._on_transcription,
            on_notification=self._on_notification_callback,
        )

        # Apply saved settings to engine
        self.engine.model_size = self.settings["model"]
        self.engine.output_mode = self.settings["output_mode"]

        # Create tray icon
        self.icon = pystray.Icon(
            name="whisper-local",
            icon=icon_idle(),
            title="Whisper Local — Idle",
            menu=self._build_menu(),
        )

        # Hotkey debounce
        self._last_hotkey_time = 0

    # ── Menu building ────────────────────────────────────────────────────────

    def _build_menu(self):
        """Build the context menu dynamically based on current state."""
        items = []
        state = self.engine.state

        if state == STATE_IDLE:
            items.append(pystray.MenuItem("Load Model", self._on_load_model))
        elif state == STATE_LOADING:
            items.append(pystray.MenuItem("Loading...", None, enabled=False))
        elif state == STATE_READY:
            items.append(pystray.MenuItem("Start English 🇺🇸", self._on_start_en))
            items.append(pystray.MenuItem("Start Português 🇧🇷", self._on_start_pt))
            items.append(pystray.Menu.SEPARATOR)
            items.append(pystray.MenuItem("Unload Model", self._on_unload_model))
        elif state == STATE_LISTENING:
            items.append(pystray.MenuItem("Stop Listening ⏹", self._on_stop_listening))
            if self.engine.language == "en":
                items.append(pystray.MenuItem("Switch to Português 🇧🇷", self._on_start_pt))
            else:
                items.append(pystray.MenuItem("Switch to English 🇺🇸", self._on_start_en))
            items.append(pystray.Menu.SEPARATOR)
            items.append(pystray.MenuItem("Unload Model", self._on_unload_model))

        items.append(pystray.Menu.SEPARATOR)

        # Model submenu
        model_items = []
        model_enabled = state == STATE_IDLE
        for label, model_id in config.MODEL_OPTIONS.items():
            is_selected = self.settings["model"] == model_id
            model_items.append(pystray.MenuItem(
                label,
                self._make_model_handler(model_id),
                checked=lambda item, mid=model_id: self.settings["model"] == mid,
                radio=True,
                enabled=model_enabled,
            ))
        items.append(pystray.MenuItem("Model", pystray.Menu(*model_items)))

        # Output mode submenu
        output_options = [
            ("Type to field", "type"),
            ("Clipboard only", "clipboard"),
            ("Both", "both"),
        ]
        output_items = []
        for label, mode in output_options:
            output_items.append(pystray.MenuItem(
                label,
                self._make_output_handler(mode),
                checked=lambda item, m=mode: self.settings["output_mode"] == m,
                radio=True,
            ))
        items.append(pystray.MenuItem("Output", pystray.Menu(*output_items)))

        items.append(pystray.Menu.SEPARATOR)

        # Run on Startup toggle
        items.append(pystray.MenuItem(
            "Run on Startup",
            self._on_toggle_startup,
            checked=lambda item: is_startup_enabled(),
        ))

        items.append(pystray.Menu.SEPARATOR)
        items.append(pystray.MenuItem("Quit", self._on_quit))

        return pystray.Menu(*items)

    def _refresh_menu(self):
        """Refresh the tray menu (rebuilds it to reflect current state)."""
        self.icon.menu = self._build_menu()

    # ── Menu handlers ────────────────────────────────────────────────────────

    def _on_load_model(self, icon, item):
        self.engine.load_model()

    def _on_unload_model(self, icon, item):
        self.engine.unload_model()

    def _on_start_en(self, icon=None, item=None):
        self.engine.start_listening("en")

    def _on_start_pt(self, icon=None, item=None):
        self.engine.start_listening("pt")

    def _on_stop_listening(self, icon=None, item=None):
        self.engine.stop_listening()

    def _make_model_handler(self, model_id):
        def handler(icon, item):
            self.settings["model"] = model_id
            self.engine.model_size = model_id
            save_settings(self.settings)
            self._refresh_menu()
        return handler

    def _make_output_handler(self, mode):
        def handler(icon, item):
            self.settings["output_mode"] = mode
            self.engine.output_mode = mode
            save_settings(self.settings)
            self._refresh_menu()
        return handler

    def _on_toggle_startup(self, icon, item):
        """Toggle the 'Run on Startup' setting."""
        currently_enabled = is_startup_enabled()
        success = set_startup(not currently_enabled)
        if success:
            state_str = "enabled" if not currently_enabled else "disabled"
            self._show_notification("Whisper Local", f"Run on Startup {state_str}")
        else:
            self._show_notification("Whisper Local", "Failed to change startup setting")
        self._refresh_menu()

    def _on_quit(self, icon, item):
        self.engine.shutdown()
        keyboard.unhook_all()
        icon.stop()

    # ── Engine callbacks ─────────────────────────────────────────────────────

    def _on_state_change(self, new_state, language):
        """Update tray icon and tooltip when engine state changes."""
        if new_state == STATE_IDLE:
            self.icon.icon = icon_idle()
            self.icon.title = "Whisper Local — Idle"
        elif new_state == STATE_LOADING:
            self.icon.icon = icon_loading()
            self.icon.title = "Whisper Local — Loading model..."
        elif new_state == STATE_READY:
            self.icon.icon = icon_ready()
            self.icon.title = "Whisper Local — Ready (model loaded)"
        elif new_state == STATE_LISTENING:
            if language == "en":
                self.icon.icon = icon_listening_en()
                self.icon.title = "Whisper Local — Listening (English)"
            else:
                self.icon.icon = icon_listening_pt()
                self.icon.title = "Whisper Local — Listening (Português)"

        self._refresh_menu()

    def _on_transcription(self, text, language, duration):
        """Called when a transcription is produced."""
        # Only notify when output includes clipboard (in "type" mode, user already sees the text)
        if self.engine.output_mode in ("clipboard", "both"):
            display_text = text if len(text) <= 80 else text[:77] + "..."
            lang_label = "EN" if language == "en" else "PT"
            self._show_notification("Whisper", f"[{lang_label}] {display_text}")

    def _on_notification_callback(self, title, message):
        """Show a Windows toast notification."""
        self._show_notification(title, message)

    def _show_notification(self, title, message):
        """Show a Windows notification via plyer."""
        try:
            notification.notify(
                title=title,
                message=message,
                app_name="Whisper Local",
                timeout=3,
            )
        except Exception:
            pass

    # ── Hotkeys ──────────────────────────────────────────────────────────────

    def _setup_hotkeys(self):
        """Register global hotkeys."""
        import time as _time

        def _debounced(callback):
            """Debounce wrapper for on_press_key (receives event arg)."""
            def wrapper(event):
                now = _time.time()
                if now - self._last_hotkey_time < 0.4:
                    return
                self._last_hotkey_time = now
                callback()
            return wrapper

        def _debounced_noarg(callback):
            """Debounce wrapper for add_hotkey (no event arg)."""
            def wrapper():
                now = _time.time()
                if now - self._last_hotkey_time < 0.4:
                    return
                self._last_hotkey_time = now
                callback()
            return wrapper

        keyboard.on_press_key(
            config.HOTKEY_ENGLISH,
            _debounced(lambda: self.engine.start_listening("en")),
        )
        keyboard.on_press_key(
            config.HOTKEY_PORTUGUESE,
            _debounced(lambda: self.engine.start_listening("pt")),
        )
        # Use add_hotkey for key combinations like "ctrl+shift+q"
        keyboard.add_hotkey(
            config.HOTKEY_QUIT,
            _debounced_noarg(lambda: self._on_quit(self.icon, None)),
        )

    # ── Run ──────────────────────────────────────────────────────────────────

    def run(self):
        """Start the tray application (blocking)."""
        self._setup_hotkeys()

        # Show startup notification
        self._show_notification(
            "Whisper Local",
            "Running in system tray.\n"
            f"F9 = English, F10 = Português\n"
            f"Model: {self.settings['model']}"
        )

        # Run the tray icon (blocks until icon.stop() is called)
        self.icon.run()


# ── Entry point ──────────────────────────────────────────────────────────────

def main():
    app = WhisperTrayApp()
    app.run()


if __name__ == "__main__":
    main()
