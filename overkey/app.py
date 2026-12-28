"""Ventana principal."""

import sys
import threading
import tkinter as tk
from tkinter import messagebox, simpledialog, ttk

from . import __version__, profiles
from .engine import Engine
from .keys import KEYS, ROWS, Key, describe

UNIT = 48
BG, KEY_BG, KEY_FG = "#14161c", "#262a35", "#e8eaf0"
CHANGED_BG, DISABLED_BG, ACCENT = "#7c5cff", "#8a2f3c", "#35d0ff"
ORIGINAL, OFF = "(original)", "(desactivada)"


class App:
    def __init__(self, root, path=None, hook_class=None):
        self.root = root
        self.path = path or profiles.default_path()
        self.profiles, self.active = profiles.load(self.path)
        self.engine = Engine()
        self.engine.mapping = self.profiles[self.active]
        self.lock = threading.Lock()
        self.selected = None
        self.hook = None

        root.title(f"Overkey {__version__}")
        root.configure(bg=BG)
        root.resizable(False, False)
        self._build()
        self._refresh()

        if hook_class:
            self.hook = hook_class(self.engine, self.lock)
            self.hook.start()
        root.protocol("WM_DELETE_WINDOW", self.close)
        self._watch()

    # --- Interfaz -----------------------------------------------------
    def _build(self):
        top = tk.Frame(self.root, bg=BG)
        top.pack(fill="x", padx=12, pady=(12, 0))
        tk.Label(top, text="Perfil", bg=BG, fg=KEY_FG).pack(side="left")
        self.profile_box = ttk.Combobox(top, state="readonly", width=22)
        self.profile_box.pack(side="left", padx=6)
        self.profile_box.bind("<<ComboboxSelected>>",
                              lambda e: self.use(self.profile_box.get()))
        ttk.Button(top, text="Nuevo", command=self.new_profile).pack(side="left")
        ttk.Button(top, text="Borrar",
                   command=self.delete_profile).pack(side="left", padx=4)
        self.toggle_button = tk.Button(top, width=14, relief="flat",
                                       command=self.toggle)
        self.toggle_button.pack(side="right")

        width = max(sum(k.width if isinstance(k, Key) else k for k in row)
                    for row in ROWS)
        self.canvas = tk.Canvas(
            self.root, width=int(width * UNIT) + 4,
            height=len(ROWS) * UNIT + 4, bg=BG, highlightthickness=0)
        self.canvas.pack(padx=12, pady=12)
        for r, row in enumerate(ROWS):
            x = 0.0
            for item in row:
                if isinstance(item, Key):
                    self._draw_key(item, x, r)
                    x += item.width
                else:
                    x += item

        bottom = tk.Frame(self.root, bg=BG)
        bottom.pack(fill="x", padx=12, pady=(0, 6))
        self.selected_label = tk.Label(
            bottom, text="Haz clic en una tecla", bg=BG, fg=ACCENT)
        self.selected_label.pack(side="left")
        self.choices = {ORIGINAL: ORIGINAL, OFF: None}
        self.choices.update({describe(k): k for k in KEYS})
        self.target_box = ttk.Combobox(
            bottom, state="disabled", width=18, values=list(self.choices))
        self.target_box.pack(side="left", padx=8)
        self.target_box.bind("<<ComboboxSelected>>",
                             lambda e: self.assign(self.target_box.get()))
        ttk.Button(bottom, text="Restaurar todo",
                   command=self.reset).pack(side="right")

        tk.Label(self.root, bg=BG, fg="#8b90a0",
                 text="Emergencia: Ctrl + Alt + F12 desactiva Overkey"
                 ).pack(pady=(0, 10))

    def _draw_key(self, key, x, row):
        tag = f"key:{key.id}"
        x0, y0 = x * UNIT + 4, row * UNIT + 4
        self.canvas.create_rectangle(
            x0, y0, x0 + key.width * UNIT - 4, y0 + UNIT - 4,
            fill=KEY_BG, outline=KEY_BG, width=2, tags=(tag, "box"))
        self.canvas.create_text(
            x0 + (key.width * UNIT - 4) / 2, y0 + (UNIT - 4) / 2,
            fill=KEY_FG, font=("Segoe UI", 8), justify="center",
            tags=(tag, "text"))
        self.canvas.tag_bind(tag, "<Button-1>",
                             lambda e, k=key.id: self.select(k))

    def _refresh(self):
        mapping = self.profiles[self.active]
        for key in KEYS.values():
            box, text = self.canvas.find_withtag(f"key:{key.id}")
            fill, label = KEY_BG, key.label
            if key.id in mapping:
                target = mapping[key.id]
                if target is None:
                    fill, label = DISABLED_BG, f"{key.label}\n✕"
                else:
                    fill = CHANGED_BG
                    label = f"{key.label}\n→{KEYS[target].label}"
            self.canvas.itemconfigure(
                box, fill=fill,
                outline=ACCENT if key.id == self.selected else fill)
            self.canvas.itemconfigure(text, text=label)
        self.profile_box.configure(values=list(self.profiles))
        self.profile_box.set(self.active)
        self._refresh_toggle()

    def _refresh_toggle(self):
        on = self.engine.enabled
        self.shown_enabled = on
        self.toggle_button.configure(
            text="● Activado" if on else "○ Desactivado",
            bg=ACCENT if on else KEY_BG, fg=BG if on else KEY_FG)

    def _watch(self):
        """Refleja en la ventana el atajo de emergencia."""
        if self.engine.enabled != self.shown_enabled:
            self._refresh_toggle()
        self.root.after(200, self._watch)

    # --- Acciones -----------------------------------------------------
    def select(self, key_id):
        self.selected = key_id
        mapping = self.profiles[self.active]
        self.selected_label.configure(text=f"{describe(key_id)} ahora es:")
        target = mapping.get(key_id, ORIGINAL)
        self.target_box.configure(state="readonly")
        self.target_box.set(
            next(n for n, v in self.choices.items() if v == target))
        self._refresh()

    def assign(self, choice):
        if not self.selected:
            return
        target = self.choices[choice]
        with self.lock:
            mapping = self.profiles[self.active]
            if target in (ORIGINAL, self.selected):
                mapping.pop(self.selected, None)
            else:
                mapping[self.selected] = target
        self._save()

    def reset(self):
        with self.lock:
            self.profiles[self.active].clear()
        if self.selected:
            self.target_box.set(ORIGINAL)
        self._save()

    def use(self, name):
        with self.lock:
            self.active = name
            self.engine.mapping = self.profiles[name]
        if self.selected:
            self.select(self.selected)
        self._save()

    def new_profile(self):
        name = simpledialog.askstring("Nuevo perfil", "Nombre:",
                                      parent=self.root)
        name = (name or "").strip()
        if not name:
            return
        self.profiles.setdefault(name, {})
        self.use(name)

    def delete_profile(self):
        if len(self.profiles) == 1:
            messagebox.showinfo("Overkey", "Debe quedar al menos un perfil.")
            return
        if messagebox.askyesno("Overkey", f"¿Borrar «{self.active}»?"):
            del self.profiles[self.active]
            self.use(next(iter(self.profiles)))

    def toggle(self):
        with self.lock:
            if self.engine.enabled:
                release = self.engine.stop()
            else:
                release, self.engine.enabled = [], True
        if self.hook:
            self.hook.send(release)
        self._refresh_toggle()

    def _save(self):
        try:
            profiles.save(self.path, self.profiles, self.active)
        except OSError as error:
            messagebox.showerror("Overkey", f"No se pudo guardar:\n{error}")
        self._refresh()

    def close(self):
        with self.lock:
            release = self.engine.stop()
        if self.hook:
            self.hook.send(release)
            self.hook.stop()
        self.root.destroy()


def main(argv=None):
    argv = sys.argv[1:] if argv is None else argv
    if sys.platform != "win32":
        sys.exit("Overkey solo funciona en Windows.")
    from .winhook import KeyboardHook
    root = tk.Tk()
    app = App(root, hook_class=KeyboardHook)
    if "--selftest" in argv:   # lo usa GitHub para comprobar que arranca
        root.after(1000, app.close)
    root.mainloop()
