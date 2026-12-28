"""Guarda y carga los perfiles en un archivo JSON."""

import json
import os
from pathlib import Path

from .keys import KEYS, is_target

DEFAULT_NAME = "Predeterminado"


def default_path():
    base = os.environ.get("APPDATA") or str(Path.home())
    return Path(base) / "Overkey" / "perfiles.json"


def _clean(mapping):
    return {
        source: target for source, target in mapping.items()
        if source in KEYS and is_target(target)
    }


def load(path):
    """Devuelve (perfiles, activo). Un archivo dañado se aparta, no se borra."""
    path = Path(path)
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
        profiles = {str(n): _clean(m) for n, m in data["profiles"].items()}
        active = data["active"]
    except FileNotFoundError:
        return {DEFAULT_NAME: {}}, DEFAULT_NAME
    except (ValueError, KeyError, TypeError, AttributeError):
        os.replace(path, path.with_suffix(".dañado.json"))
        return {DEFAULT_NAME: {}}, DEFAULT_NAME
    if not profiles:
        profiles = {DEFAULT_NAME: {}}
    if active not in profiles:
        active = next(iter(profiles))
    return profiles, active


def load_apps(path, profiles):
    """Vínculos programa -> perfil. Llamar después de load()."""
    try:
        apps = json.loads(Path(path).read_text(encoding="utf-8"))["apps"]
        return {str(a).lower(): p for a, p in apps.items() if p in profiles}
    except (OSError, ValueError, KeyError, TypeError, AttributeError):
        return {}


def save(path, profiles, active, apps=None):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    temp = path.with_suffix(".tmp")
    temp.write_text(
        json.dumps({"active": active, "profiles": profiles,
                    "apps": apps or {}},
                   ensure_ascii=False, indent=2),
        encoding="utf-8")
    os.replace(temp, path)
