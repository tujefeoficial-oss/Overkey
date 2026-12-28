"""Ventana principal."""

import ntpath
import sys
import threading
import tkinter as tk
from tkinter import filedialog, messagebox, simpledialog, ttk

from . import __version__, profiles, startup
from .engine import Engine
from .keys import (COMBO, FN, KEYS, LAYER, MODTAP, ROWS, SOCD, SOCD_PAIRS,
                   TEXT, TOGGLE, Key, describe, parse_combo, parse_key)
from .polling import PollingWindow

UNIT = 48
BG, KEY_BG, KEY_FG = "#14161c", "#262a35", "#e8eaf0"
CHANGED_BG, DISABLED_BG, ACCENT = "#7c5cff", "#8a2f3c", "#35d0ff"
ORIGINAL, OFF = "(original)", "(desactivada)"
TYPE_TEXT, TYPE_COMBO = "(escribir un texto…)", "(atajo, ej. Ctrl+C…)"
TYPE_TOGGLE, TYPE_MODTAP = "(alternar una tecla…)", "(tocar / mantener…)"
FN_CHOICE = "(tecla Fn: activa la capa)"
ASKED = (TYPE_TEXT, TYPE_COMBO, TYPE_TOGGLE, TYPE_MODTAP)
PRESSED = "#4ade80"
GD_PROFILE, GD_EXE = "Geometry Dash", "geometrydash.exe"
# Solo quita las teclas que te sacan del juego. Las de salto (Espacio, ↑, W)
# quedan intactas: pasar directo es lo más rápido que puede hacer Overkey.
GD_MAPPING = {"WinIzq": None, "WinDer": None}


class App:
    def __init__(self, root, path=None, hook_class=None, reader=None,
                 autostart=None, restore=False):
        self.root = root
        self.path = path or profiles.default_path()
        self.profiles, self.active = profiles.load(self.path)
        self.apps = profiles.load_apps(self.path, self.profiles)
        self.base = self.active      # perfil elegido a mano
        self.reader = reader
        self.autostart = autostart   # función que escribe en el registro
        self.settings_path = profiles.Path(self.path).with_name("ajustes.json")
        self.settings = startup.load_settings(self.settings_path)
        self.most_pressed = 0
        self.shown_pressed = set()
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
        if autostart:
            self.apply_autostart()   # también actualiza la ruta del .exe
        if restore and self.settings["enabled"]:
            self.toggle()
        self._watch()
        if reader:
            self._follow()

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

        options = tk.Frame(self.root, bg=BG)
        options.pack(fill="x", padx=12, pady=(8, 0))
        self.layer = tk.StringVar(value="")
        for text, value in (("Capa base", ""), ("Capa Fn", FN)):
            tk.Radiobutton(
                options, text=text, value=value, variable=self.layer,
                tristatevalue="ninguna",
                command=self.change_layer, bg=BG, fg=KEY_FG, selectcolor=BG,
                activebackground=BG, activeforeground=KEY_FG).pack(side="left")
        self.socd = {}
        for pair in reversed(SOCD_PAIRS):
            var = self.socd[pair] = tk.BooleanVar()
            tk.Checkbutton(
                options, text=f"SOCD {pair.replace('+', '/')}", variable=var,
                command=lambda p=pair: self.set_socd(p), bg=BG, fg=KEY_FG,
                selectcolor=BG, activebackground=BG, activeforeground=KEY_FG
            ).pack(side="right")

        width = max(sum(k.width if isinstance(k, Key) else k for k in row)
                    for row in ROWS)
        self.canvas = tk.Canvas(
            self.root, width=int(width * UNIT) + 4,
            height=len(ROWS) * UNIT + 4, bg=BG, highlightthickness=0)
        self.canvas.pack(padx=12, pady=12)
        self.drag = None             # (tecla arrastrada, x, y) al pulsar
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
            bottom, text="Arrastra una tecla sobre otra, o haz clic",
            bg=BG, fg=ACCENT)
        self.selected_label.pack(side="left")
        self.choices = {ORIGINAL: ORIGINAL, OFF: None,
                        TYPE_TEXT: TYPE_TEXT, TYPE_COMBO: TYPE_COMBO,
                        TYPE_TOGGLE: TYPE_TOGGLE, TYPE_MODTAP: TYPE_MODTAP,
                        FN_CHOICE: LAYER}
        self.choices.update({describe(k): k for k in KEYS})
        self.target_box = ttk.Combobox(
            bottom, state="disabled", width=26, values=list(self.choices))
        self.target_box.pack(side="left", padx=8)
        self.target_box.bind("<<ComboboxSelected>>",
                             lambda e: self.assign(self.target_box.get()))
        ttk.Button(bottom, text="Restaurar todo",
                   command=self.reset).pack(side="right")

        tools = tk.Frame(self.root, bg=BG)
        tools.pack(fill="x", padx=12, pady=(0, 6))
        ttk.Button(tools, text="Polling rate",
                   command=lambda: PollingWindow(self.root)).pack(side="left")
        ttk.Button(tools, text="Vincular a un juego…",
                   command=self.link_app).pack(side="left", padx=4)
        ttk.Button(tools, text="Quitar vínculos",
                   command=self.unlink_apps).pack(side="left")
        ttk.Button(tools, text="Modo GD",
                   command=self.gd_mode).pack(side="left", padx=4)
        self.tester_label = tk.Label(tools, bg=BG, fg=PRESSED)
        self.tester_label.pack(side="right")
        self.links_label = tk.Label(self.root, bg=BG, fg="#8b90a0")
        self.links_label.pack()

        self.autostart_var = tk.BooleanVar(value=self.settings["autostart"])
        tk.Checkbutton(
            self.root, text="Iniciar con Windows", variable=self.autostart_var,
            command=self.change_autostart, bg=BG, fg=KEY_FG, selectcolor=BG,
            activebackground=BG, activeforeground=KEY_FG).pack()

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
        self.canvas.tag_bind(tag, "<ButtonPress-1>",
                             lambda e, k=key.id: self.drag_start(k, e))
        self.canvas.tag_bind(tag, "<B1-Motion>", self.drag_move)
        self.canvas.tag_bind(tag, "<ButtonRelease-1>", self.drag_end)

    # --- Arrastrar y soltar -------------------------------------------
    def key_at(self, x, y):
        for item in reversed(self.canvas.find_overlapping(x, y, x, y)):
            for tag in self.canvas.gettags(item):
                if tag.startswith("key:"):
                    return tag[4:]
        return None

    def drag_start(self, key_id, event):
        self.drag = (key_id, event.x, event.y)

    def drag_move(self, event):
        if not self.drag:
            return
        key_id, x, y = self.drag
        self.canvas.delete("ghost")
        if abs(event.x - x) + abs(event.y - y) < 8:
            return
        self.canvas.configure(cursor="hand2")
        text = self.canvas.create_text(
            event.x, event.y - 20, text=KEYS[key_id].label, fill=BG,
            font=("Segoe UI", 10, "bold"), tags="ghost")
        x0, y0, x1, y1 = self.canvas.bbox(text)
        back = self.canvas.create_rectangle(
            x0 - 8, y0 - 4, x1 + 8, y1 + 4, fill=ACCENT, outline=ACCENT,
            tags="ghost")
        self.canvas.tag_lower(back, text)

    def drag_end(self, event):
        if not self.drag:
            return
        source, x, y = self.drag
        self.drag = None
        self.canvas.delete("ghost")
        self.canvas.configure(cursor="")
        destination = self.key_at(event.x, event.y)
        if abs(event.x - x) + abs(event.y - y) < 8 or destination == source:
            self.select(source)
        elif destination:
            self.copy_key(source, destination)

    def copy_key(self, source, destination):
        """La tecla de destino pasa a funcionar como la arrastrada."""
        self.select(destination)
        self.assign(self._name_of(source))

    def _refresh(self):
        mapping = self.profiles[self.active]
        for pair, var in self.socd.items():
            var.set(SOCD + pair in mapping)
        for key in KEYS.values():
            box, text = self.canvas.find_withtag(f"key:{key.id}")
            fill, label = KEY_BG, key.label
            entry = self.layer.get() + key.id
            if entry in mapping:
                target = mapping[entry]
                if target is None:
                    fill, label = DISABLED_BG, f"{key.label}\n✕"
                elif target.startswith(TEXT):
                    fill, label = CHANGED_BG, f"{key.label}\n✎"
                elif target == LAYER:
                    fill, label = CHANGED_BG, f"{key.label}\nFn"
                elif target.startswith(TOGGLE):
                    other = KEYS[target[len(TOGGLE):]].label
                    fill, label = CHANGED_BG, f"{key.label}\n⇄{other}"
                elif target.startswith(MODTAP):
                    tap, hold = target[len(MODTAP):].split("+")
                    fill = CHANGED_BG
                    label = f"{key.label}\n{KEYS[tap].label}|{KEYS[hold].label}"
                elif target.startswith(COMBO):
                    fill, label = CHANGED_BG, f"{key.label}\n⌘"
                else:
                    fill = CHANGED_BG
                    label = f"{key.label}\n→{KEYS[target].label}"
            self.canvas.itemconfigure(
                box, fill=fill,
                outline=ACCENT if key.id == self.selected else fill)
            self.canvas.itemconfigure(text, text=label)
        self.shown_pressed = set()   # para volver a pintar el probador
        linked = [app for app, name in self.apps.items() if name == self.active]
        self.links_label.configure(
            text=f"Este perfil se activa con: {', '.join(linked)}"
            if linked else "")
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
        """Refleja el atajo de emergencia y las teclas pulsadas."""
        if self.engine.enabled != self.shown_enabled:
            self._refresh_toggle()
            self._remember_enabled()
        with self.lock:
            pressed = self.engine.pressed()
            held = self.engine.tick()
        self._send(held)
        if pressed != self.shown_pressed:
            for key_id in pressed | self.shown_pressed:
                box = self.canvas.find_withtag(f"key:{key_id}")[0]
                fill = self.canvas.itemcget(box, "fill")
                edge = ACCENT if key_id == self.selected else fill
                self.canvas.itemconfigure(
                    box, outline=PRESSED if key_id in pressed else edge)
            self.shown_pressed = pressed
            self.most_pressed = max(self.most_pressed, len(pressed))
            self.tester_label.configure(
                text=f"Pulsadas: {len(pressed)}  ·  máximo: "
                     f"{self.most_pressed}")
        self.root.after(50, self._watch)

    def _follow(self):
        """Cambia de perfil según el programa que está delante."""
        name = self.apps.get(self.reader(), self.base)
        if name != self.active:
            self._switch(name)
        self.root.after(500, self._follow)

    # --- Acciones -----------------------------------------------------
    def select(self, key_id):
        self.selected = key_id
        mapping = self.profiles[self.active]
        self.selected_label.configure(text=f"{describe(key_id)} ahora es:")
        target = mapping.get(self.layer.get() + key_id, ORIGINAL)
        self.target_box.configure(state="readonly")
        self.target_box.set(self._name_of(target))
        self._refresh()

    def _name_of(self, target):
        if isinstance(target, str) and target.startswith(
                (TEXT, COMBO, TOGGLE, MODTAP)):
            return target
        return next(n for n, v in self.choices.items() if v == target)

    def _ask_macro(self, choice):
        if choice == TYPE_TEXT:
            text = simpledialog.askstring(
                "Texto", "Texto que escribirá la tecla:", parent=self.root)
            return TEXT + text[:500] if text else ORIGINAL
        if choice == TYPE_TOGGLE:
            key = self._ask_key("Tecla que se queda pulsada (ej. Shift):")
            return TOGGLE + key if key else ORIGINAL
        if choice == TYPE_MODTAP:
            tap = self._ask_key("Al TOCAR envía (ej. Esc):")
            hold = tap and self._ask_key("Al MANTENER envía (ej. Ctrl):")
            return f"{MODTAP}{tap}+{hold}" if hold else ORIGINAL
        text = simpledialog.askstring(
            "Atajo", "Teclas unidas con +, por ejemplo Ctrl+Shift+Esc:",
            parent=self.root)
        if not text:
            return ORIGINAL
        combo = parse_combo(text)
        if not combo:
            messagebox.showerror("Overkey", "No reconozco alguna de las teclas.")
        return combo or ORIGINAL

    def _ask_key(self, question):
        text = simpledialog.askstring("Overkey", question, parent=self.root)
        if not text:
            return None
        key = parse_key(text)
        if not key:
            messagebox.showerror("Overkey", "No reconozco esa tecla.")
        return key

    def change_layer(self):
        if self.selected:
            self.select(self.selected)
        else:
            self._refresh()

    def set_socd(self, pair):
        with self.lock:
            mapping = self.profiles[self.active]
            if self.socd[pair].get():
                mapping[SOCD + pair] = "si"
            else:
                mapping.pop(SOCD + pair, None)
        self._save()

    def assign(self, choice):
        if not self.selected:
            return
        target = self.choices[choice]
        if target in ASKED:
            target = self._ask_macro(target)
        with self.lock:
            mapping = self.profiles[self.active]
            entry = self.layer.get() + self.selected
            unchanged = target == self.selected and not self.layer.get()
            if target == ORIGINAL or unchanged:
                mapping.pop(entry, None)
            else:
                mapping[entry] = target
        self.target_box.set(self._name_of(mapping.get(entry, ORIGINAL)))
        self._save()

    def reset(self):
        with self.lock:
            self.profiles[self.active].clear()
        if self.selected:
            self.target_box.set(ORIGINAL)
        self._save()

    def use(self, name):
        self.base = name
        self._switch(name)
        self._save()

    def _switch(self, name):
        with self.lock:
            self.active = name
            release = self.engine.switch(self.profiles[name])
        self._send(release)
        if self.selected:
            self.select(self.selected)
        else:
            self._refresh()

    def link_app(self):
        path = filedialog.askopenfilename(
            parent=self.root, title="Elige el .exe del juego o programa",
            filetypes=[("Programas", "*.exe")])
        if path:
            self.apps[ntpath.basename(path).lower()] = self.active
            self._save()

    def unlink_apps(self):
        self.apps = {a: p for a, p in self.apps.items() if p != self.active}
        self._save()

    def gd_mode(self):
        """Perfil ligero que se activa solo al jugar Geometry Dash."""
        self.profiles.setdefault(GD_PROFILE, dict(GD_MAPPING))
        self.apps[GD_EXE] = GD_PROFILE
        if not self.engine.enabled:
            self.toggle()
        self._save()
        messagebox.showinfo("Modo GD", (
            "Listo. Al abrir Geometry Dash se usa el perfil «Geometry Dash»: "
            "tecla Windows bloqueada y saltos sin cambios.\n\n"
            "En el juego y la PC revisa:\n"
            "• Opciones: activa «Click Between Steps».\n"
            "• Pon el monitor en su máxima frecuencia.\n"
            "• Usa el teclado por cable.\n"
            "• Cierra programas que no necesites.\n\n"
            "Si envías récords, revisa las reglas de esa lista."))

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
            self.apps = {a: p for a, p in self.apps.items()
                         if p in self.profiles}
            self.use(next(iter(self.profiles)))

    def toggle(self):
        with self.lock:
            if self.engine.enabled:
                release = self.engine.stop()
            else:
                release, self.engine.enabled = [], True
        self._send(release)
        self._refresh_toggle()
        self._remember_enabled()

    def change_autostart(self):
        self.settings["autostart"] = self.autostart_var.get()
        self._save_settings()
        if self.autostart:
            self.apply_autostart()

    def apply_autostart(self):
        try:
            self.autostart(self.settings["autostart"])
        except OSError as error:
            messagebox.showerror(
                "Overkey", f"No se pudo cambiar el inicio:\n{error}")

    def _remember_enabled(self):
        self.settings["enabled"] = self.engine.enabled
        self._save_settings()

    def _save_settings(self):
        try:
            startup.save_settings(self.settings_path, self.settings)
        except OSError:
            pass                     # no es grave: se usan los de siempre

    def _save(self):
        try:
            profiles.save(self.path, self.profiles, self.base, self.apps)
        except OSError as error:
            messagebox.showerror("Overkey", f"No se pudo guardar:\n{error}")
        self._refresh()

    def _send(self, events):
        if self.hook and events:
            self.hook.send(events)

    def close(self):
        with self.lock:
            release = self.engine.stop()
        self._send(release)
        if self.hook:
            self.hook.stop()
        self.root.destroy()


def main(argv=None):
    argv = sys.argv[1:] if argv is None else argv
    if sys.platform != "win32":
        sys.exit("Overkey solo funciona en Windows.")
    from .foreground import make_reader
    from .winhook import KeyboardHook
    testing = "--selftest" in argv   # lo usa GitHub para ver que arranca
    if not testing and startup.already_running():
        if startup.FLAG not in argv:
            root = tk.Tk()
            root.withdraw()
            messagebox.showinfo(
                "Overkey", "Overkey ya está abierto. Míralo en la barra de "
                           "tareas.")
            root.destroy()
        return
    root = tk.Tk()
    boot = startup.FLAG in argv
    app = App(root, hook_class=KeyboardHook, reader=make_reader(),
              autostart=None if testing else startup.set_autostart,
              restore=boot)
    if boot:
        root.iconify()
    if testing:
        PollingWindow(root)
        root.after(1000, app.close)
    root.mainloop()
