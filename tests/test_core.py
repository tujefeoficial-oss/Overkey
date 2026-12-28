import tempfile
import unittest
from pathlib import Path

from overkey import profiles
from overkey.engine import ALTGR_FAKE_CTRL, Engine
from overkey.keys import BY_CODE, KEYS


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


class ProfileTests(unittest.TestCase):
    def test_round_trip(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "p.json"
            data = {"Juego": {"A": "B", "WinIzq": None}}
            profiles.save(path, data, "Juego")
            self.assertEqual(profiles.load(path), (data, "Juego"))

    def test_damaged_file_is_kept(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "p.json"
            path.write_text("{roto", encoding="utf-8")
            self.assertEqual(profiles.load(path)[1], profiles.DEFAULT_NAME)
            self.assertTrue(path.with_suffix(".dañado.json").exists())


if __name__ == "__main__":
    unittest.main()
