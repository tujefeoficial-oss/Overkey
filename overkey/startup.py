"""Inicio con Windows, ajustes y control de copia única."""

import ctypes
import json
import os
import sys
from pathlib import Path

RUN_KEY = r"Software\Microsoft\Windows\CurrentVersion\Run"
FLAG = "--inicio"


def command():
    """Línea que Windows ejecutará al iniciar sesión."""
    if getattr(sys, "frozen", False):          # Overkey.exe
        return f'"{sys.executable}" {FLAG}'
    python = Path(sys.executable).with_name("pythonw.exe")
    script = Path(__file__).resolve().parent.parent / "main.py"
    return f'"{python}" "{script}" {FLAG}'


def set_autostart(enabled, name="Overkey"):
    """Añade o quita la entrada del usuario actual (no pide administrador)."""
    import winreg
    with winreg.CreateKey(winreg.HKEY_CURRENT_USER, RUN_KEY) as key:
        if enabled:
            winreg.SetValueEx(key, name, 0, winreg.REG_SZ, command())
        else:
            try:
                winreg.DeleteValue(key, name)
            except FileNotFoundError:
                pass


def load_settings(path):
    settings = {"autostart": True, "enabled": False}
    try:
        data = json.loads(Path(path).read_text(encoding="utf-8"))
        settings.update(
            {k: bool(data[k]) for k in settings if k in data})
    except (OSError, ValueError, TypeError):
        pass
    return settings


def save_settings(path, settings):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    temp = path.with_suffix(".tmp")
    temp.write_text(json.dumps(settings), encoding="utf-8")
    os.replace(temp, path)


def already_running():
    """Crea un mutex con nombre; el sistema lo libera al cerrar."""
    kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
    kernel32.CreateMutexW.restype = ctypes.c_void_p
    kernel32.CreateMutexW.argtypes = [
        ctypes.c_void_p, ctypes.c_int, ctypes.c_wchar_p]
    kernel32.CreateMutexW(None, False, "Local\\OverkeyUnaSolaCopia")
    return ctypes.get_last_error() == 183      # ya existía
