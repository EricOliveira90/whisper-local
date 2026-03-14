# 🎤 Whisper Local

Local, real-time speech-to-text using [Faster-Whisper](https://github.com/SYSTRAN/faster-whisper). All processing runs on your CPU — no cloud, no API keys. Transcriptions are typed directly into whatever text field you're focused on.

## Quick Start (Tray App)

### 1. Setup

```bash
python -m venv venv
venv\Scripts\activate
pip install -r requirements.txt
```

### 2. Launch

**Double-click `launch.bat`** — a microphone icon appears in your system tray. That's it!

Or run manually:
```bash
python tray_app.py         # with console (for debugging)
pythonw tray_app.py        # silent (no console window)
```

### 3. Use

| Action | Hotkey | Tray Menu |
|--------|--------|-----------|
| Start English dictation | **F9** | Right-click → Start English |
| Start Portuguese dictation | **F10** | Right-click → Start Português |
| Stop listening | Same key again | Right-click → Stop Listening |
| Quit | **Ctrl+Shift+Q** | Right-click → Quit |

1. Click into any text field (email, chat, document, IDE, browser…)
2. Press **F9** (English) or **F10** (Portuguese)
3. Speak — your words are typed directly into the focused field
4. Press the same key to stop, or it auto-stops after 30s of silence

## System Tray Icon

The tray icon color tells you the current state at a glance:

| Color | State | RAM Usage |
|-------|-------|-----------|
| ⚪ **Gray** | Idle — no model loaded | ~15 MB |
| 🟡 **Yellow** | Loading model… | Increasing |
| 🔵 **Dark Blue** | Ready — model loaded, not listening | ~1-2 GB |
| 🔵 **Bright Blue** | Listening (English) | ~1-2 GB |
| 🟢 **Green** | Listening (Portuguese) | ~1-2 GB |

## RAM Management

The Whisper model uses **~1-2 GB of RAM** when loaded. The tray app manages this intelligently:

- **Model loads on demand**: Press F9/F10 and the model auto-loads if not already loaded (~5-15s)
- **Auto-stop**: If no speech is detected for 30 seconds, listening stops automatically (model stays loaded)
- **Auto-unload**: If you don't use it for 10 minutes after stopping, the model is unloaded and RAM is freed
- **Manual control**: Right-click tray → **Load Model** / **Unload Model** at any time

You're always notified via Windows notifications when the model loads, unloads, or auto-stops.

## Tray Menu Options

### Model Selection

Right-click → **Model** to choose (only when model is not loaded):

| Model | Speed | Quality | Notes |
|-------|-------|---------|-------|
| **Tiny** | ⚡⚡⚡⚡⚡ | ★★ | Fastest, lower accuracy |
| **Base** | ⚡⚡⚡⚡ | ★★★ | Fast, decent accuracy |
| **Small** | ⚡⚡⚡ | ★★★★ | Good balance |
| **Turbo** | ⚡⚡ | ★★★★★ | Best quality/speed ratio (default) |

### Output Mode

Right-click → **Output** to choose (changeable anytime):

| Mode | Description |
|------|-------------|
| **Type to field** | Types directly into the focused text field (default) |
| **Clipboard only** | Copies transcription to clipboard |
| **Both** | Types into field AND copies to clipboard |

Your selections are saved to `settings.json` and persist across restarts.

## Configuration

Edit `config.py` for advanced settings:

| Setting | Default | Description |
|---------|---------|-------------|
| `MODEL_SIZE` | `large-v3-turbo` | Default model (overridden by tray selection) |
| `COMPUTE_TYPE` | `int8` | Quantization (`int8` fastest on CPU) |
| `DEVICE` | `cpu` | `cpu` or `cuda` (GPU) |
| `BEAM_SIZE` | `5` | Higher = more accurate, slower (1 = greedy) |
| `SILENCE_THRESHOLD` | `1.5` | Seconds of silence before transcribing a segment |
| `MAX_RECORD_SECONDS` | `30` | Max recording before forced transcription |
| `AUTO_STOP_SECONDS` | `30` | Auto-stop listening after this many seconds of silence |
| `AUTO_UNLOAD_MINUTES` | `10` | Auto-unload model after this many minutes idle |
| `OUTPUT_MODE` | `type` | Default output mode (`type`, `clipboard`, `both`) |
| `HOTKEY_ENGLISH` | `f9` | Hotkey for English |
| `HOTKEY_PORTUGUESE` | `f10` | Hotkey for Portuguese |

## Standalone Mode (Terminal)

The original terminal-based transcriber still works:

```bash
python transcriber.py
```

This shows a console UI with colored output and is useful for debugging.

## Building the Windows Installer

You can build a standalone Windows executable and installer — no Python needed on the target machine.

### Prerequisites

```bash
# 1. Install dependencies (if not already done)
pip install -r requirements.txt

# 2. Install PyInstaller
pip install pyinstaller

# 3. Install Inno Setup (for the installer)
winget install --id JRSoftware.InnoSetup -e --accept-package-agreements
```

### Build

**Option A: One-click build** — double-click `build.bat` (handles everything automatically)

**Option B: Manual build**
```bash
# Generate the application icon
python create_icon.py

# Build the executable with PyInstaller
pyinstaller whisper_local.spec --noconfirm

# Build the installer with Inno Setup
"C:\Program Files (x86)\Inno Setup 6\ISCC.exe" installer.iss
```

### Output

| File | Description |
|------|-------------|
| `dist\WhisperLocal\WhisperLocal.exe` | Standalone executable (can be run directly) |
| `dist\WhisperLocalSetup.exe` | Windows installer |

### Installer Features

- Installs to Program Files (or user's AppData if no admin)
- Creates Start Menu shortcuts
- Optional Desktop shortcut
- Optional "Run on Windows Startup" (adds registry entry)
- Includes a proper uninstaller (via Add/Remove Programs)
- Option to launch the app after installation

### Run on Startup

You can enable/disable startup in two ways:
1. **During installation**: Check "Run on Windows startup" in the installer
2. **Anytime**: Right-click the tray icon → **Run on Startup** (toggleable checkbox)

This uses the Windows registry (`HKCU\Software\Microsoft\Windows\CurrentVersion\Run`) and does not require admin privileges.

## Project Structure

```
whisper-local/
├── launch.bat          # Double-click to start tray app (no console)
├── tray_app.py         # System tray application
├── engine.py           # Core transcription engine (TranscriberEngine class)
├── transcriber.py      # Standalone terminal transcriber
├── config.py           # Configuration defaults
├── startup.py          # Windows startup registry management
├── settings.json       # User preferences (auto-created by tray app)
├── requirements.txt    # Python dependencies
├── create_icon.py      # Generates icon.ico for the executable
├── whisper_local.spec  # PyInstaller build specification
├── build.bat           # One-click build script (exe + installer)
├── installer.iss       # Inno Setup installer script
└── README.md           # This file
```

## Troubleshooting

- **Tray icon not visible**: Click the "^" arrow in the Windows taskbar to find it in the overflow area. You can drag it to the main tray.
- **Hotkeys not working**: Run as Administrator (required for global hotkeys on Windows).
- **Model loading is slow**: First load downloads the model. Subsequent loads are faster due to caching.
- **Text not typing into field**: Make sure a text field has focus before speaking. Check that output mode is set to "Type to field".
- **High RAM usage**: Right-click tray → Unload Model when not in use, or rely on auto-unload (10 min default).
- **Wrong language**: Make sure you're using the right hotkey (F9 = English, F10 = Portuguese).

## Requirements

- Python 3.9+
- Windows 10/11 (for system tray and global hotkeys)
- Microphone
- ~2 GB disk space (for the Turbo model, downloaded on first use)
