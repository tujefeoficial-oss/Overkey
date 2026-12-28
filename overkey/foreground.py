"""Nombre del programa que está en primer plano (Windows)."""

import ctypes
import ntpath
from ctypes import wintypes


def make_reader():
    user32 = ctypes.WinDLL("user32")
    kernel32 = ctypes.WinDLL("kernel32")
    user32.GetForegroundWindow.restype = wintypes.HWND
    user32.GetWindowThreadProcessId.argtypes = [
        wintypes.HWND, ctypes.POINTER(wintypes.DWORD)]
    kernel32.OpenProcess.restype = wintypes.HANDLE
    kernel32.OpenProcess.argtypes = [
        wintypes.DWORD, wintypes.BOOL, wintypes.DWORD]
    kernel32.QueryFullProcessImageNameW.argtypes = [
        wintypes.HANDLE, wintypes.DWORD, wintypes.LPWSTR,
        ctypes.POINTER(wintypes.DWORD)]
    kernel32.CloseHandle.argtypes = [wintypes.HANDLE]

    def read():
        pid = wintypes.DWORD()
        user32.GetWindowThreadProcessId(
            user32.GetForegroundWindow(), ctypes.byref(pid))
        process = kernel32.OpenProcess(0x1000, False, pid.value)
        if not process:
            return ""
        try:
            name = ctypes.create_unicode_buffer(1024)
            size = wintypes.DWORD(len(name))
            if not kernel32.QueryFullProcessImageNameW(
                    process, 0, name, ctypes.byref(size)):
                return ""
            return ntpath.basename(name.value).lower()
        finally:
            kernel32.CloseHandle(process)

    return read
