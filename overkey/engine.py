"""Decide qué hacer con cada pulsación. No depende de Windows."""

from .keys import BY_CODE

DISABLED = None
# Ctrl falso que Windows envía junto con AltGr en teclados en español.
ALTGR_FAKE_CTRL = 0x21D
# Atajo de emergencia: Ctrl + Alt + F12 (teclas físicas).
PANIC_GROUPS = ({"CtrlIzq", "CtrlDer"}, {"AltIzq", "AltGr"})
PANIC_KEY = "F12"


class Engine:
    def __init__(self):
        self.mapping = {}
        self.enabled = False
        self._held = {}        # tecla física -> tecla que se envió al pulsarla
        self._physical = set()

    def handle(self, scan, extended, is_down):
        """Devuelve (bloquear_original, [(id_tecla_a_enviar, pulsada)])."""
        if scan == ALTGR_FAKE_CTRL:
            return self.enabled and "AltGr" in self.mapping, []
        if scan == 0x36:
            extended = False   # algunos equipos marcan el Shift derecho
        key = BY_CODE.get((scan, extended))
        if key is None:
            return False, []

        if is_down:
            self._physical.add(key.id)
        else:
            self._physical.discard(key.id)

        if (is_down and self.enabled and key.id == PANIC_KEY
                and all(self._physical & group for group in PANIC_GROUPS)):
            return True, self.stop()

        # Una tecla ya pulsada se suelta igual que se pulsó, aunque
        # entretanto cambie el perfil o se desactive el programa.
        if key.id in self._held:
            target = self._held[key.id] if is_down else self._held.pop(key.id)
            return True, [] if target is DISABLED else [(target, is_down)]

        if not (is_down and self.enabled and key.id in self.mapping):
            return False, []

        target = self.mapping[key.id]
        self._held[key.id] = target
        return True, [] if target is DISABLED else [(target, True)]

    def stop(self):
        """Desactiva y devuelve las teclas que hay que soltar."""
        self.enabled = False
        release = [(t, False) for t in self._held.values() if t is not DISABLED]
        # Se recuerdan como bloqueadas hasta que el usuario las suelte.
        self._held = {source: DISABLED for source in self._held}
        return release
