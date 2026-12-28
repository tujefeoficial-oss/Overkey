"""Ventana de polling rate."""

import tkinter as tk
import webbrowser
from tkinter import ttk

from . import usb

BG, FG = "#14161c", "#e8eaf0"
COLORS = {"ok": "#4ade80", "aviso": "#facc15", "peligro": "#f87171"}
HIDUSBF_URL = "https://github.com/LordOfMice/hidusbf"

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

        row = tk.Frame(self, bg=BG)
        row.pack(fill="x")
        self.box = ttk.Combobox(row, state="readonly", width=44)
        self.box.pack(side="left")
        self.box.bind("<<ComboboxSelected>>", lambda e: self.show())
        ttk.Button(row, text="Buscar de nuevo",
                   command=self.search).pack(side="left", padx=(8, 0))

        self.info = self._label(FG)
        self.wanted = tk.IntVar(value=500)
        rates = tk.Frame(self, bg=BG)
        rates.pack(anchor="w")
        for hz in usb.RATES:
            tk.Radiobutton(
                rates, text=f"{hz} Hz", value=hz, variable=self.wanted,
                command=self.show, bg=BG, fg=FG, selectcolor=BG,
                activebackground=BG, activeforeground=FG
            ).pack(side="left", padx=(0, 10))
        self.warning = self._label(FG)
        self.steps = self._label("#8b90a0")
        ttk.Button(self, text="Abrir la página de hidusbf",
                   command=lambda: webbrowser.open(HIDUSBF_URL)
                   ).pack(anchor="w")
        self.search()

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
        self.show()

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
        native = self.keyboards[index].hz
        self.info.configure(text=f"Tasa nativa declarada: {native} Hz")
        level, text = usb.advice(native, hz)
        self.warning.configure(text=text, fg=COLORS[level])
