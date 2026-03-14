"""
Startup management for Whisper Local.

Manages Windows startup registration via the registry
(HKCU\\Software\\Microsoft\\Windows\\CurrentVersion\\Run).
Uses HKCU so no admin privileges are required.
"""

import os
import sys
import winreg

APP_NAME = "WhisperLocal"
REG_PATH = r"Software\Microsoft\Windows\CurrentVersion\Run"


def _get_exe_path():
    """Get the path to the executable (frozen or script)."""
    if getattr(sys, "frozen", False):
        # Running as PyInstaller bundle
        return sys.executable
    else:
        # Running as script — use pythonw with tray_app.py
        script_dir = os.path.dirname(os.path.abspath(__file__))
        tray_script = os.path.join(script_dir, "tray_app.py")
        # Try venv pythonw first
        venv_pythonw = os.path.join(script_dir, "venv", "Scripts", "pythonw.exe")
        if os.path.exists(venv_pythonw):
            return f'"{venv_pythonw}" "{tray_script}"'
        return f'pythonw "{tray_script}"'


def is_startup_enabled():
    """Check if the app is registered to run on Windows startup."""
    try:
        key = winreg.OpenKey(winreg.HKEY_CURRENT_USER, REG_PATH, 0, winreg.KEY_READ)
        try:
            value, _ = winreg.QueryValueEx(key, APP_NAME)
            winreg.CloseKey(key)
            return True
        except FileNotFoundError:
            winreg.CloseKey(key)
            return False
    except Exception:
        return False


def enable_startup():
    """Register the app to run on Windows startup."""
    try:
        exe_path = _get_exe_path()
        key = winreg.OpenKey(winreg.HKEY_CURRENT_USER, REG_PATH, 0, winreg.KEY_SET_VALUE)
        winreg.SetValueEx(key, APP_NAME, 0, winreg.REG_SZ, exe_path)
        winreg.CloseKey(key)
        return True
    except Exception:
        return False


def disable_startup():
    """Remove the app from Windows startup."""
    try:
        key = winreg.OpenKey(winreg.HKEY_CURRENT_USER, REG_PATH, 0, winreg.KEY_SET_VALUE)
        try:
            winreg.DeleteValue(key, APP_NAME)
        except FileNotFoundError:
            pass
        winreg.CloseKey(key)
        return True
    except Exception:
        return False


def set_startup(enabled):
    """Enable or disable startup registration."""
    if enabled:
        return enable_startup()
    else:
        return disable_startup()
