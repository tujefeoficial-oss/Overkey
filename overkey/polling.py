"""Ventana de polling rate."""

import ctypes
import hashlib
import ntpath
import tkinter as tk
import webbrowser
from tkinter import filedialog, messagebox, simpledialog, ttk

from . import usb

BG, FG = "#14161c", "#e8eaf0"
COLORS = {"ok": "#4ade80", "aviso": "#facc15", "peligro": "#f87171"}
HIDUSBF_URL = "https://github.com/LordOfMice/hidusbf"
# Solo evita activarlo sin querer: el código es público.
DEVELOPER_HASH = "3e5432820ec0f1374c11ffad155f791675d6a147ac722d22b1b620381fefb94b"


def is_developer_key(text):
    return hashlib.sha256(text.encode()).hexdigest() == DEVELOPER_HASH

STEPS = """Para cambiarlo se usa hidusbf, un driver de otro autor:
1. Descárgalo y abre su Setup.exe como administrador.
2. Selecciona tu teclado (mira el VID y PID de arriba).
3. Marca «Filter On Device», elige {hz} Hz y reinicia el dispositivo.

Ten a mano un mouse u otro teclado por si deja de responder.
Puede pedir desactivar la «Integridad de memoria» de Windows,
lo que reduce la seguridad del equipo."""


class PollingWindow(tk.Toplevel):
    def __init__(self, master, finder=usb.list_keyboards):
        super().__init__(master, bg=BG, padx=16, pady=14)
        self.title("Polling rate")
        self.resizable(False, False)
        self.finder = finder
        self.keyboards = []
        self.unlocked = False

        row = tk.Frame(self, bg=BG)
        row.pack(fill="x")
        self.box = ttk.Combobox(row, state="readonly", width=44)
        self.box.pack(side="left")
        self.box.bind("<<ComboboxSelected>>", lambda e: self.select_safe())
        ttk.Button(row, text="Buscar de nuevo",
                   command=self.search).pack(side="left", padx=(8, 0))

        self.info = self._label(FG)
        self.wanted = tk.IntVar(value=500)
        self.rates = tk.Frame(self, bg=BG)
        self.rates.pack(anchor="w")
        self.developer = ttk.Button(self, text="Modo desarrollador…",
                                    command=self.unlock)
        self.developer.pack(anchor="w", pady=(8, 0))
        self.warning = self._label(FG)
        self.steps = self._label("#8b90a0")
        ttk.Button(self, text="Abrir la página de hidusbf",
                   command=lambda: webbrowser.open(HIDUSBF_URL)
                   ).pack(anchor="w")
        self.search()

    def select_safe(self):
        """Marca la tasa nativa y muestra solo las que no la superan."""
        index = self.box.current()
        native = (self.keyboards[index].hz
                  if 0 <= index < len(self.keyboards) else 0)
        rates = usb.RATES + usb.DEVELOPER_RATES
        if not self.unlocked:
            rates = tuple(hz for hz in rates if hz <= native)
        self._set_rates(rates)
        if native:
            self.wanted.set(native)
        self.show()

    def _set_rates(self, rates):
        for button in self.rates.winfo_children():
            button.destroy()
        for hz in rates:
            tk.Radiobutton(
                self.rates, text=f"{hz} Hz", value=hz, variable=self.wanted,
                command=self.show, bg=BG, fg=FG, selectcolor=BG,
                activebackground=BG, activeforeground=FG
            ).pack(side="left", padx=(0, 10))

    def unlock(self):
        key = simpledialog.askstring(
            "Modo desarrollador", "Clave:", show="*", parent=self)
        if key is None:
            return
        if not is_developer_key(key):
            messagebox.showerror("Overkey", "Clave incorrecta.", parent=self)
            return
        self.developer.destroy()
        self.unlocked = True
        self.select_safe()
        ttk.Button(self, text="Forzar máximo…",
                   command=self.force_max).pack(anchor="w", pady=(8, 0))

    def force_max(self):
        index = self.box.current()
        if not 0 <= index < len(self.keyboards):
            messagebox.showinfo(
                "Overkey", "No hay un teclado USB detectado.", parent=self)
            return
        keyboard = self.keyboards[index]
        hz = usb.max_hz(keyboard.speed)
        self.wanted.set(hz)
        self.show()
        if not messagebox.askokcancel("Forzar máximo", (
                f"El tope de la conexión de tu teclado es {hz} Hz.\n\n"
                "Forzarlo puede dejar el teclado sin responder. Ten a mano "
                "un mouse.\n\nElige ahora el Setup.exe de hidusbf. En su "
                f"ventana: selecciona el teclado (VID {keyboard.vid:04X} "
                f"PID {keyboard.pid:04X}), marca «Filter On Device», elige "
                f"{hz} y pulsa «Restart»."), parent=self):
            return
        path = filedialog.askopenfilename(
            parent=self, title="Setup.exe de hidusbf",
            filetypes=[("Setup.exe", "Setup.exe")])
        if not path:
            return
        path = ntpath.normpath(path)
        result = ctypes.windll.shell32.ShellExecuteW(
            None, "runas", path, None, ntpath.dirname(path), 1)
        if result <= 32:
            messagebox.showerror(
                "Overkey", "No se pudo abrir hidusbf.", parent=self)

    def _label(self, color):
        label = tk.Label(self, bg=BG, fg=color, justify="left",
                         wraplength=460)
        label.pack(anchor="w", pady=8)
        return label

    def search(self):
        try:
            self.keyboards = self.finder()
        except OSError:
            self.keyboards = []
        self.box.configure(values=[
            f"{k.name}  (VID {k.vid:04X} PID {k.pid:04X})"
            for k in self.keyboards])
        if self.keyboards:
            self.box.current(0)
        else:
            self.box.set("")
        self.select_safe()

    def show(self):
        index = self.box.current()
        hz = self.wanted.get()
        self.steps.configure(text=STEPS.format(hz=hz))
        if not 0 <= index < len(self.keyboards):
            self.info.configure(text=(
                "No encontré un teclado USB. Los Bluetooth, PS/2 y los "
                "integrados de portátil no se pueden leer. Algunos receptores "
                "inalámbricos tampoco."))
            self.warning.configure(text="")
            return
        keyboard = self.keyboards[index]
        native = keyboard.hz
        self.info.configure(
            text=f"Máximo seguro (tasa nativa declarada): {native} Hz")
        level, text = usb.advice(native, hz, keyboard.speed)
        self.warning.configure(text=text, fg=COLORS[level])
        if hz == native:
            self.steps.configure(text=(
                "Windows usa esta tasa por defecto. Si no la cambiaste con "
                "otro programa, no tienes que hacer nada."))
        elif hz > 1000 and keyboard.speed < usb.HIGH_SPEED:
            self.steps.configure(text="")
