"""Intercepta el teclado en Windows y envía las teclas reasignadas."""

import ctypes
import threading
from ctypes import wintypes

from .keys import KEYS, TEXT

WH_KEYBOARD_LL = 13
WM_QUIT = 0x0012
WM_KEYDOWN, WM_SYSKEYDOWN = 0x0100, 0x0104
LLKHF_EXTENDED = 0x01
LLKHF_INJECTED = 0x10
INPUT_KEYBOARD = 1
KEYEVENTF_EXTENDEDKEY = 0x0001
KEYEVENTF_KEYUP = 0x0002
KEYEVENTF_UNICODE = 0x0004
KEYEVENTF_SCANCODE = 0x0008
VK_NUMLOCK = 0x90

ULONG_PTR = ctypes.c_size_t
LRESULT = ctypes.c_ssize_t


class KBDLLHOOKSTRUCT(ctypes.Structure):
    _fields_ = [("vkCode", wintypes.DWORD), ("scanCode", wintypes.DWORD),
                ("flags", wintypes.DWORD), ("time", wintypes.DWORD),
                ("dwExtraInfo", ULONG_PTR)]


class KEYBDINPUT(ctypes.Structure):
    _fields_ = [("wVk", wintypes.WORD), ("wScan", wintypes.WORD),
                ("dwFlags", wintypes.DWORD), ("time", wintypes.DWORD),
                ("dwExtraInfo", ULONG_PTR)]


class MOUSEINPUT(ctypes.Structure):
    _fields_ = [("dx", wintypes.LONG), ("dy", wintypes.LONG),
                ("mouseData", wintypes.DWORD), ("dwFlags", wintypes.DWORD),
                ("time", wintypes.DWORD), ("dwExtraInfo", ULONG_PTR)]


class _INPUTUNION(ctypes.Union):
    # MOUSEINPUT es el miembro más grande y fija el tamaño que exige Windows.
    _fields_ = [("ki", KEYBDINPUT), ("mi", MOUSEINPUT)]


class INPUT(ctypes.Structure):
    _anonymous_ = ("u",)
    _fields_ = [("type", wintypes.DWORD), ("u", _INPUTUNION)]


class KeyboardHook:
    def __init__(self, engine, lock):
        self.engine = engine
        self.lock = lock
        self._thread = None
        self._thread_id = None
        self._ready = threading.Event()
        self._error = None

        user32 = ctypes.WinDLL("user32", use_last_error=True)
        kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
        self._hookproc = ctypes.WINFUNCTYPE(
            LRESULT, ctypes.c_int, wintypes.WPARAM, wintypes.LPARAM)
        user32.SetWindowsHookExW.argtypes = [
            ctypes.c_int, self._hookproc, wintypes.HINSTANCE, wintypes.DWORD]
        user32.SetWindowsHookExW.restype = wintypes.HHOOK
        user32.CallNextHookEx.argtypes = [
            wintypes.HHOOK, ctypes.c_int, wintypes.WPARAM, wintypes.LPARAM]
        user32.CallNextHookEx.restype = LRESULT
        user32.UnhookWindowsHookEx.argtypes = [wintypes.HHOOK]
        user32.SendInput.argtypes = [
            wintypes.UINT, ctypes.POINTER(INPUT), ctypes.c_int]
        user32.GetMessageW.argtypes = [
            ctypes.POINTER(wintypes.MSG), wintypes.HWND,
            wintypes.UINT, wintypes.UINT]
        user32.PostThreadMessageW.argtypes = [
            wintypes.DWORD, wintypes.UINT, wintypes.WPARAM, wintypes.LPARAM]
        kernel32.GetModuleHandleW.argtypes = [wintypes.LPCWSTR]
        kernel32.GetModuleHandleW.restype = wintypes.HMODULE
        self.user32, self.kernel32 = user32, kernel32

    def start(self):
        self._thread = threading.Thread(target=self._run, daemon=True)
        self._thread.start()
        if not self._ready.wait(5):
            raise OSError("El gancho de teclado no respondió")
        if self._error:
            raise self._error

    def stop(self):
        if self._thread and self._thread.is_alive():
            self.user32.PostThreadMessageW(self._thread_id, WM_QUIT, 0, 0)
            self._thread.join(2)

    def send(self, events):
        for key_id, is_down in events:
            if key_id.startswith(TEXT):
                self._type(key_id[len(TEXT):])
                continue
            key = KEYS[key_id]
            flags = 0 if is_down else KEYEVENTF_KEYUP
            if key.extended:
                flags |= KEYEVENTF_EXTENDEDKEY
            self._input(key.scan, flags | KEYEVENTF_SCANCODE)

    def _type(self, text):
        data = text.encode("utf-16-le")
        for i in range(0, len(data), 2):
            unit = int.from_bytes(data[i:i + 2], "little")
            self._input(unit, KEYEVENTF_UNICODE)
            self._input(unit, KEYEVENTF_UNICODE | KEYEVENTF_KEYUP)

    def _input(self, scan, flags):
        item = INPUT(type=INPUT_KEYBOARD)
        item.ki = KEYBDINPUT(0, scan, flags, 0, 0)
        self.user32.SendInput(1, ctypes.byref(item), ctypes.sizeof(INPUT))

    def _callback(self, code, wparam, lparam):
        if code == 0:
            data = ctypes.cast(lparam, ctypes.POINTER(KBDLLHOOKSTRUCT))[0]
            if not data.flags & LLKHF_INJECTED:
                extended = bool(data.flags & LLKHF_EXTENDED)
                if data.vkCode == VK_NUMLOCK:
                    return self.user32.CallNextHookEx(None, code, wparam, lparam)
                is_down = wparam in (WM_KEYDOWN, WM_SYSKEYDOWN)
                with self.lock:
                    block, events = self.engine.handle(
                        data.scanCode, extended, is_down)
                self.send(events)
                if block:
                    return 1
        return self.user32.CallNextHookEx(None, code, wparam, lparam)

    def _run(self):
        self._thread_id = self.kernel32.GetCurrentThreadId()
        callback = self._hookproc(self._callback)
        hook = self.user32.SetWindowsHookExW(
            WH_KEYBOARD_LL, callback,
            self.kernel32.GetModuleHandleW(None), 0)
        if not hook:
            self._error = ctypes.WinError(ctypes.get_last_error())
            self._ready.set()
            return
        self._ready.set()
        msg = wintypes.MSG()
        while self.user32.GetMessageW(ctypes.byref(msg), None, 0, 0) > 0:
            pass
        self.user32.UnhookWindowsHookEx(hook)
