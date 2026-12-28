"""Teclas físicas, identificadas por su código de escaneo."""

from typing import NamedTuple


class Key(NamedTuple):
    id: str          # nombre estable que se guarda en los perfiles
    label: str       # texto que se ve en pantalla
    scan: int
    extended: bool = False
    width: float = 1.0


def _k(id, scan, label=None, ext=False, w=1.0):
    return Key(id, label or id, scan, ext, w)


# Cada fila es una lista de teclas; un número es un espacio en blanco.
# Las etiquetas siguen la distribución latinoamericana.
ROWS = [
    [_k("Esc", 0x01), 1.0,
     _k("F1", 0x3B), _k("F2", 0x3C), _k("F3", 0x3D), _k("F4", 0x3E), 0.5,
     _k("F5", 0x3F), _k("F6", 0x40), _k("F7", 0x41), _k("F8", 0x42), 0.5,
     _k("F9", 0x43), _k("F10", 0x44), _k("F11", 0x57), _k("F12", 0x58), 0.25,
     _k("ImprPant", 0x37, "Impr", True), _k("BloqDespl", 0x46, "Despl")],

    [_k("Grave", 0x29, "|"), _k("1", 0x02), _k("2", 0x03), _k("3", 0x04),
     _k("4", 0x05), _k("5", 0x06), _k("6", 0x07), _k("7", 0x08),
     _k("8", 0x09), _k("9", 0x0A), _k("0", 0x0B), _k("Apostrofo", 0x0C, "'"),
     _k("Interrogacion", 0x0D, "¿"), _k("Retroceso", 0x0E, "⌫", w=2.0), 0.25,
     _k("Insert", 0x52, "Ins", True), _k("Inicio", 0x47, ext=True),
     _k("RePag", 0x49, ext=True)],

    [_k("Tab", 0x0F, w=1.5), _k("Q", 0x10), _k("W", 0x11), _k("E", 0x12),
     _k("R", 0x13), _k("T", 0x14), _k("Y", 0x15), _k("U", 0x16),
     _k("I", 0x17), _k("O", 0x18), _k("P", 0x19), _k("Acento", 0x1A, "´"),
     _k("Mas", 0x1B, "+"), _k("Enter", 0x1C, w=1.5), 0.25,
     _k("Supr", 0x53, ext=True), _k("Fin", 0x4F, ext=True),
     _k("AvPag", 0x51, ext=True)],

    [_k("BloqMayus", 0x3A, "Bloq Mayús", w=1.75), _k("A", 0x1E), _k("S", 0x1F),
     _k("D", 0x20), _k("F", 0x21), _k("G", 0x22), _k("H", 0x23),
     _k("J", 0x24), _k("K", 0x25), _k("L", 0x26), _k("Ñ", 0x27),
     _k("LlaveIzq", 0x28, "{"), _k("LlaveDer", 0x2B, "}")],

    [_k("ShiftIzq", 0x2A, "Shift", w=1.25), _k("MenorQue", 0x56, "<"),
     _k("Z", 0x2C), _k("X", 0x2D), _k("C", 0x2E), _k("V", 0x2F),
     _k("B", 0x30), _k("N", 0x31), _k("M", 0x32), _k("Coma", 0x33, ","),
     _k("Punto", 0x34, "."), _k("Guion", 0x35, "-"),
     _k("ShiftDer", 0x36, "Shift", w=2.75), 1.25,
     _k("Arriba", 0x48, "↑", True)],

    [_k("CtrlIzq", 0x1D, "Ctrl", w=1.25), _k("WinIzq", 0x5B, "Win", True, 1.25),
     _k("AltIzq", 0x38, "Alt", w=1.25), _k("Espacio", 0x39, w=6.25),
     _k("AltGr", 0x38, "AltGr", True, 1.25),
     _k("WinDer", 0x5C, "Win", True, 1.25),
     _k("Menu", 0x5D, "Menú", True, 1.25),
     _k("CtrlDer", 0x1D, "Ctrl", True, 1.25), 0.25,
     _k("Izquierda", 0x4B, "←", True), _k("Abajo", 0x50, "↓", True),
     _k("Derecha", 0x4D, "→", True)],
]

KEYS = {key.id: key for row in ROWS for key in row if isinstance(key, Key)}
BY_CODE = {(key.scan, key.extended): key for key in KEYS.values()}


TEXT, COMBO = "texto:", "atajo:"
TOGGLE, MODTAP, LAYER = "alternar:", "modtap:", "capa"
FN = "fn:"                      # prefijo de las entradas de la capa Fn
SOCD_PAIRS = ("A+D", "W+S")
SOCD = "socd:"
ALIASES = {"ctrl": "CtrlIzq", "control": "CtrlIzq", "shift": "ShiftIzq",
           "alt": "AltIzq", "win": "WinIzq", "altgr": "AltGr"}


def parse_combo(text):
    """'Ctrl+C' -> 'atajo:CtrlIzq+C'; None si alguna tecla no existe."""
    names = {key_id.lower(): key_id for key_id in KEYS}
    names.update(ALIASES)
    parts = [names.get(part.strip().lower()) for part in text.split("+")]
    return None if None in parts else COMBO + "+".join(parts)


def parse_key(text):
    """Nombre escrito por el usuario -> id de tecla, o None."""
    combo = parse_combo(text)
    if not combo or "+" in combo:
        return None
    return combo[len(COMBO):]


def is_entry(source, target):
    """¿Es válida esta línea de un perfil?"""
    if source.startswith(SOCD):
        return source[len(SOCD):] in SOCD_PAIRS and target == "si"
    if source.startswith(FN):
        source = source[len(FN):]
    return source in KEYS and is_target(target)


def is_target(target):
    """¿Es un destino válido para una tecla?"""
    if target is None:
        return True
    if not isinstance(target, str):
        return False
    if target.startswith(TEXT):
        return len(target) > len(TEXT)
    if target.startswith(COMBO):
        return all(part in KEYS for part in target[len(COMBO):].split("+"))
    if target.startswith(TOGGLE):
        return target[len(TOGGLE):] in KEYS
    if target.startswith(MODTAP):
        parts = target[len(MODTAP):].split("+")
        return len(parts) == 2 and all(part in KEYS for part in parts)
    return target == LAYER or target in KEYS


def describe(key_id):
    """Nombre sin ambigüedades para listas (hay dos Shift, dos Ctrl...)."""
    key = KEYS[key_id]
    labels = [k.label for k in KEYS.values()]
    return key.id if labels.count(key.label) > 1 else key.label
