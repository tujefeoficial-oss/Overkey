"""Decide qué hacer con cada pulsación. No depende de Windows."""

import time

from .keys import (BY_CODE, COMBO, FN, LAYER, MODTAP, SOCD, SOCD_PAIRS,
                   TEXT, TOGGLE)

DISABLED = None
# Ctrl falso que Windows envía junto con AltGr en teclados en español.
ALTGR_FAKE_CTRL = 0x21D
# Atajo de emergencia: Ctrl + Alt + F12 (teclas físicas).
PANIC_GROUPS = ({"CtrlIzq", "CtrlDer"}, {"AltIzq", "AltGr"})
PANIC_KEY = "F12"
TAP_SECONDS = 0.2


def _is_plain(target):
    """¿Es una reasignación simple a otra tecla?"""
    return (target is not DISABLED and target != LAYER
            and not target.startswith((TEXT, COMBO, TOGGLE, MODTAP)))


class Engine:
    def __init__(self, clock=time.monotonic):
        self.clock = clock
        self.mapping = {}
        self.enabled = False
        self._held = {}        # tecla física -> destino usado al pulsarla
        self._physical = set()
        self._toggled = set()  # teclas que se quedan pulsadas
        self._layer = set()    # teclas Fn que se están manteniendo
        self._pending = {}     # tocar/mantener sin decidir: fuente -> hora
        self._holding = {}     # tocar/mantener ya decidido: fuente -> tecla

    def pressed(self):
        """Teclas físicas que están pulsadas ahora."""
        return set(self._physical)

    def handle(self, scan, extended, is_down):
        """Devuelve (bloquear_original, [(id_tecla_a_enviar, pulsada)])."""
        if scan == ALTGR_FAKE_CTRL:
            return self.enabled and "AltGr" in self.mapping, []
        if scan == 0x36:
            extended = False   # algunos equipos marcan el Shift derecho
        key = BY_CODE.get((scan, extended))
        if key is None:
            return False, []

        repeat = is_down and key.id in self._physical
        if is_down:
            self._physical.add(key.id)
        else:
            self._physical.discard(key.id)

        if (is_down and self.enabled and key.id == PANIC_KEY
                and all(self._physical & group for group in PANIC_GROUPS)):
            return True, self.stop()

        # Pulsar otra tecla decide que un tocar/mantener es "mantener".
        first = self._resolve(list(self._pending)) if is_down and not repeat \
            else []
        block, events = self._key(key.id, is_down, repeat)
        if first:
            if not block:      # se reenvía para que llegue después
                block, events = True, [(key.id, True)]
            events = first + events
        return block, events

    def _key(self, key_id, is_down, repeat):
        # Una tecla ya pulsada se suelta igual que se pulsó, aunque
        # entretanto cambie el perfil o se desactive el programa.
        if key_id in self._held:
            target = self._held[key_id]
            if not is_down:
                del self._held[key_id]
                return True, self._release(key_id, target)
            return True, [(target, True)] if _is_plain(target) else []

        if not self.enabled:
            return False, []
        entry = key_id
        if self._layer and FN + key_id in self.mapping:
            entry = FN + key_id
        if entry not in self.mapping:
            return self._socd(key_id, is_down, repeat)
        if not is_down:
            return False, []

        target = self.mapping[entry]
        self._held[key_id] = target
        return True, self._press(key_id, target)

    def _press(self, key_id, target):
        if target is DISABLED:
            return []
        if target == LAYER:
            self._layer.add(key_id)
            return []
        if target.startswith(MODTAP):
            self._pending[key_id] = self.clock()
            return []
        if target.startswith(TOGGLE):
            other = target[len(TOGGLE):]
            down = other not in self._toggled
            self._toggled ^= {other}
            return [(other, down)]
        if target.startswith(COMBO):
            keys = target[len(COMBO):].split("+")
            return ([(k, True) for k in keys]
                    + [(k, False) for k in reversed(keys)])
        return [(target, True)]

    def _release(self, key_id, target):
        self._layer.discard(key_id)
        if _is_plain(target):
            return [(target, False)]
        if target is not DISABLED and target.startswith(MODTAP):
            if key_id in self._holding:
                return [(self._holding.pop(key_id), False)]
            started = self._pending.pop(key_id, None)
            if started is not None and self.clock() - started < TAP_SECONDS:
                tap = target[len(MODTAP):].split("+")[0]
                return [(tap, True), (tap, False)]
        return []

    def _resolve(self, sources):
        events = []
        for source in sources:
            del self._pending[source]
            hold = self._held[source][len(MODTAP):].split("+")[1]
            self._holding[source] = hold
            events.append((hold, True))
        return events

    def tick(self):
        """Pasa a "mantener" lo que lleva demasiado tiempo pulsado."""
        limit = self.clock() - TAP_SECONDS
        return self._resolve(
            [s for s, started in self._pending.items() if started <= limit])

    def _socd(self, key_id, is_down, repeat):
        """Entre dos direcciones opuestas gana la última pulsada."""
        for pair in SOCD_PAIRS:
            keys = pair.split("+")
            if SOCD + pair not in self.mapping or key_id not in keys:
                continue
            other = keys[1 - keys.index(key_id)]
            if other not in self._physical or other in self._held:
                break
            if repeat:
                break
            return False, [(other, not is_down)]
        return False, []

    def switch(self, mapping):
        """Cambia de perfil y devuelve las teclas que hay que soltar."""
        self.mapping = mapping
        release = [(k, False) for k in sorted(self._toggled)]
        self._toggled.clear()
        return release

    def stop(self):
        """Desactiva y devuelve las teclas que hay que soltar."""
        self.enabled = False
        release = [(t, False) for t in self._held.values() if _is_plain(t)]
        release += [(t, False) for t in self._holding.values()]
        release += self.switch(self.mapping)
        self._layer.clear()
        self._pending.clear()
        self._holding.clear()
        # Se recuerdan como bloqueadas hasta que el usuario las suelte.
        self._held = {source: DISABLED for source in self._held}
        return release
