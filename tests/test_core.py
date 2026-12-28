import sys
import tempfile
import unittest
from pathlib import Path

from overkey import profiles, startup, usb
from overkey.polling import is_developer_key
from overkey.engine import ALTGR_FAKE_CTRL, Engine
from overkey.keys import BY_CODE, KEYS, parse_combo


def engine(mapping):
    e = Engine()
    e.mapping, e.enabled = mapping, True
    return e


def press(e, key_id, down=True):
    key = KEYS[key_id]
    return e.handle(key.scan, key.extended, down)


class EngineTests(unittest.TestCase):
    def test_codes_are_unique(self):
        self.assertEqual(len(BY_CODE), len(KEYS))

    def test_remap_and_disable(self):
        e = engine({"BloqMayus": "Esc", "WinIzq": None})
        self.assertEqual(press(e, "BloqMayus"), (True, [("Esc", True)]))
        self.assertEqual(press(e, "BloqMayus", False), (True, [("Esc", False)]))
        self.assertEqual(press(e, "WinIzq"), (True, []))
        self.assertEqual(press(e, "A"), (False, []))

    def test_disabled_program_does_nothing(self):
        e = engine({"A": "B"})
        e.enabled = False
        self.assertEqual(press(e, "A"), (False, []))

    def test_release_matches_press_after_profile_change(self):
        e = engine({"A": "B"})
        press(e, "A")
        e.mapping = {"A": "C"}
        self.assertEqual(press(e, "A", False), (True, [("B", False)]))

    def test_stop_releases_held_keys_once(self):
        e = engine({"A": "ShiftIzq"})
        press(e, "A")
        self.assertEqual(e.stop(), [("ShiftIzq", False)])
        self.assertEqual(press(e, "A", False), (True, []))

    def test_panic_shortcut(self):
        e = engine({"CtrlIzq": None, "F12": "A"})
        press(e, "CtrlIzq")
        press(e, "AltIzq")
        self.assertEqual(press(e, "F12"), (True, []))
        self.assertFalse(e.enabled)

    def test_altgr_fake_ctrl(self):
        self.assertTrue(engine({"AltGr": "A"}).handle(
            ALTGR_FAKE_CTRL, False, True)[0])
        self.assertFalse(engine({}).handle(ALTGR_FAKE_CTRL, False, True)[0])


class MacroTests(unittest.TestCase):
    def test_combo_runs_once(self):
        e = engine({"A": parse_combo("Ctrl+C")})
        self.assertEqual(press(e, "A")[1], [
            ("CtrlIzq", True), ("C", True), ("C", False), ("CtrlIzq", False)])
        self.assertEqual(press(e, "A"), (True, []))       # autorrepetición
        self.assertEqual(press(e, "A", False), (True, []))

    def test_text_and_unknown_combo(self):
        e = engine({"A": "texto:hola"})
        self.assertEqual(press(e, "A")[1], [("texto:hola", True)])
        self.assertEqual(e.stop(), [])
        self.assertIsNone(parse_combo("Ctrl+NoExiste"))


class AdvancedTests(unittest.TestCase):
    def test_socd_last_input_wins(self):
        e = engine({"socd:A+D": "si"})
        press(e, "A")
        self.assertEqual(press(e, "D"), (False, [("A", False)]))
        self.assertEqual(press(e, "D"), (False, []))
        self.assertEqual(press(e, "D", False), (False, [("A", True)]))
        self.assertEqual(press(e, "A", False), (False, []))

    def test_fn_layer(self):
        e = engine({"AltGr": "capa", "fn:I": "Arriba"})
        self.assertEqual(press(e, "I"), (False, []))
        press(e, "I", False)
        press(e, "AltGr")
        self.assertEqual(press(e, "I")[1], [("Arriba", True)])
        press(e, "AltGr", False)
        self.assertEqual(press(e, "I", False)[1], [("Arriba", False)])

    def test_tap_and_hold(self):
        now = [0.0]
        e = engine({"BloqMayus": "modtap:Esc+CtrlIzq"})
        e.clock = lambda: now[0]
        press(e, "BloqMayus")
        self.assertEqual(press(e, "BloqMayus", False)[1],
                         [("Esc", True), ("Esc", False)])
        press(e, "BloqMayus")
        self.assertEqual(press(e, "C"),
                         (True, [("CtrlIzq", True), ("C", True)]))
        press(e, "C", False)
        self.assertEqual(press(e, "BloqMayus", False)[1], [("CtrlIzq", False)])
        press(e, "BloqMayus")
        now[0] = 1.0
        self.assertEqual(e.tick(), [("CtrlIzq", True)])
        self.assertEqual(e.stop(), [("CtrlIzq", False)])

    def test_toggle(self):
        e = engine({"F1": "alternar:ShiftIzq"})
        self.assertEqual(press(e, "F1")[1], [("ShiftIzq", True)])
        press(e, "F1", False)
        self.assertEqual(e.switch({}), [("ShiftIzq", False)])

    def test_developer_key_and_high_rates(self):
        self.assertTrue(is_developer_key("1234Facil"))
        self.assertFalse(is_developer_key("otra"))
        self.assertEqual(usb.advice(1000, 8000, usb.FULL_SPEED)[0], "peligro")
        self.assertEqual(usb.advice(8000, 8000, usb.HIGH_SPEED)[0], "ok")
        self.assertEqual(usb.max_hz(usb.FULL_SPEED), 1000)
        self.assertEqual(usb.max_hz(usb.HIGH_SPEED), 8000)


class UsbTests(unittest.TestCase):
    def test_effective_rate(self):
        self.assertEqual(usb.effective_hz(usb.LOW_SPEED, 1), 125)
        self.assertEqual(usb.effective_hz(usb.FULL_SPEED, 10), 125)
        self.assertEqual(usb.effective_hz(usb.FULL_SPEED, 1), 1000)
        self.assertEqual(usb.effective_hz(usb.HIGH_SPEED, 4), 1000)

    def test_finds_keyboard_interface(self):
        mouse = bytes([9, 4, 0, 0, 1, 3, 1, 2, 0, 7, 5, 0x81, 3, 8, 0, 1])
        keyboard = bytes([9, 4, 1, 0, 1, 3, 1, 1, 0, 7, 5, 0x82, 3, 8, 0, 4])
        self.assertIsNone(usb.keyboard_interval(mouse))
        self.assertEqual(usb.keyboard_interval(mouse + keyboard), 4)

    def test_advice(self):
        self.assertEqual(usb.advice(125, 1000)[0], "peligro")
        self.assertEqual(usb.advice(125, 500)[0], "aviso")
        self.assertEqual(usb.advice(1000, 1000)[0], "ok")


class StartupTests(unittest.TestCase):
    def test_settings(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "a.json"
            self.assertEqual(startup.load_settings(path),
                             {"autostart": True, "enabled": False})
            startup.save_settings(path, {"autostart": False, "enabled": True})
            self.assertEqual(startup.load_settings(path),
                             {"autostart": False, "enabled": True})

    @unittest.skipUnless(sys.platform == "win32", "solo Windows")
    def test_registry(self):
        import winreg

        def read():
            with winreg.OpenKey(winreg.HKEY_CURRENT_USER,
                                startup.RUN_KEY) as key:
                return winreg.QueryValueEx(key, "OverkeyPrueba")[0]

        startup.set_autostart(True, "OverkeyPrueba")
        try:
            self.assertTrue(read().endswith(startup.FLAG))
        finally:
            startup.set_autostart(False, "OverkeyPrueba")
        self.assertRaises(FileNotFoundError, read)


class ProfileTests(unittest.TestCase):
    def test_round_trip(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "p.json"
            data = {"Juego": {"A": "B", "WinIzq": None}}
            profiles.save(path, data, "Juego")
            self.assertEqual(profiles.load(path), (data, "Juego"))

    def test_macros_and_apps_are_saved(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "p.json"
            data = {"Juego": {"A": "texto:gg", "B": "atajo:CtrlIzq+C"}}
            profiles.save(path, data, "Juego", {"cs2.exe": "Juego"})
            self.assertEqual(profiles.load(path)[0], data)
            self.assertEqual(profiles.load_apps(path, data),
                             {"cs2.exe": "Juego"})

    def test_damaged_file_is_kept(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "p.json"
            path.write_text("{roto", encoding="utf-8")
            self.assertEqual(profiles.load(path)[1], profiles.DEFAULT_NAME)
            self.assertTrue(path.with_suffix(".dañado.json").exists())


if __name__ == "__main__":
    unittest.main()
