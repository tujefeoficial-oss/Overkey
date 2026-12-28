"""Lee la tasa de sondeo que cada teclado USB declara. Solo lectura."""

import ctypes
import struct
from ctypes import wintypes
from typing import NamedTuple

LOW_SPEED, FULL_SPEED, HIGH_SPEED = 0, 1, 2
RATES = (125, 250, 500, 1000)
DEVELOPER_RATES = (2000, 4000, 8000)


class Keyboard(NamedTuple):
    name: str
    vid: int
    pid: int
    speed: int
    hz: int


def effective_hz(speed, interval):
    """Frecuencia que usa Windows para un bInterval dado."""
    interval = max(1, interval)
    if speed >= HIGH_SPEED:
        return int(8000 / 2 ** (min(interval, 16) - 1))
    period = 1
    while period * 2 <= min(interval, 32):
        period *= 2
    if speed == LOW_SPEED:
        period = max(period, 8)
    return 1000 // period


def keyboard_interval(config):
    """bInterval de la interfaz de teclado, o None si no es un teclado."""
    offset, in_keyboard, found = 0, False, []
    while offset + 2 <= len(config):
        length, kind = config[offset], config[offset + 1]
        if length < 2 or offset + length > len(config):
            break
        if kind == 4 and length >= 9:        # interfaz: HID, boot, teclado
            in_keyboard = tuple(config[offset + 5:offset + 8]) == (3, 1, 1)
        elif kind == 5 and length >= 7 and in_keyboard:
            address, attributes = config[offset + 2], config[offset + 3]
            if address & 0x80 and attributes & 3 == 3:  # interrupción, entrada
                found.append(config[offset + 6])
        offset += length
    return min(found) if found else None


def max_hz(speed):
    """Tope que permite la conexión USB, no una garantía del teclado."""
    return 8000 if speed >= HIGH_SPEED else 1000


def advice(native_hz, wanted_hz, speed=FULL_SPEED):
    """Devuelve (nivel, texto) para la tasa que se quiere usar."""
    if wanted_hz > 1000 and speed < HIGH_SPEED:
        return "peligro", (f"Tu teclado no puede llegar a {wanted_hz} Hz: su "
                           "conexión USB tiene un máximo de 1000 Hz.")
    if wanted_hz <= native_hz:
        return "ok", f"{wanted_hz} Hz está dentro de lo que declara tu teclado."
    text = (f"Tu teclado declara {native_hz} Hz nativos, así que {wanted_hz} Hz "
            "es forzarlo.")
    if native_hz < 1000 and wanted_hz > 500:
        return "peligro", (text + " Por encima de 500 Hz puede no funcionar, "
                           "fallar o desconectarse.")
    return "aviso", text + " Puede que no notes mejora o que falle."


# --- Acceso a Windows ----------------------------------------------------

IOCTL_NODE_INFORMATION = 0x220408
IOCTL_DESCRIPTOR = 0x220410
IOCTL_CONNECTION_EX = 0x220448


class _GUID(ctypes.Structure):
    _fields_ = [("a", wintypes.DWORD), ("b", wintypes.WORD),
                ("c", wintypes.WORD), ("d", ctypes.c_ubyte * 8)]


class _InterfaceData(ctypes.Structure):
    _fields_ = [("cbSize", wintypes.DWORD), ("guid", _GUID),
                ("flags", wintypes.DWORD), ("reserved", ctypes.c_size_t)]


def _hub_paths(setupapi):
    guid = _GUID(0xF18A0E88, 0xC30C, 0x11D0, (ctypes.c_ubyte * 8)(
        0x88, 0x15, 0x00, 0xA0, 0xC9, 0x06, 0xBE, 0xD8))
    setupapi.SetupDiGetClassDevsW.restype = ctypes.c_void_p
    setupapi.SetupDiGetClassDevsW.argtypes = [
        ctypes.c_void_p, wintypes.LPCWSTR, wintypes.HWND, wintypes.DWORD]
    setupapi.SetupDiEnumDeviceInterfaces.argtypes = [
        ctypes.c_void_p, ctypes.c_void_p, ctypes.c_void_p,
        wintypes.DWORD, ctypes.c_void_p]
    setupapi.SetupDiGetDeviceInterfaceDetailW.argtypes = [
        ctypes.c_void_p, ctypes.c_void_p, ctypes.c_void_p,
        wintypes.DWORD, ctypes.c_void_p, ctypes.c_void_p]
    setupapi.SetupDiDestroyDeviceInfoList.argtypes = [ctypes.c_void_p]
    devices = setupapi.SetupDiGetClassDevsW(
        ctypes.byref(guid), None, None, 0x12)    # presentes, con interfaz
    if devices in (None, ctypes.c_void_p(-1).value):
        return
    try:
        index = 0
        while True:
            data = _InterfaceData(cbSize=ctypes.sizeof(_InterfaceData))
            if not setupapi.SetupDiEnumDeviceInterfaces(
                    devices, None, ctypes.byref(guid), index,
                    ctypes.byref(data)):
                return
            index += 1
            detail = ctypes.create_string_buffer(2048)
            # cbSize de SP_DEVICE_INTERFACE_DETAIL_DATA_W
            size = 8 if ctypes.sizeof(ctypes.c_void_p) == 8 else 6
            struct.pack_into("<I", detail, 0, size)
            if setupapi.SetupDiGetDeviceInterfaceDetailW(
                    devices, ctypes.byref(data), detail, len(detail),
                    None, None):
                yield ctypes.wstring_at(ctypes.addressof(detail) + 4)
    finally:
        setupapi.SetupDiDestroyDeviceInfoList(devices)


def list_keyboards():
    setupapi = ctypes.WinDLL("setupapi", use_last_error=True)
    kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
    kernel32.CreateFileW.restype = wintypes.HANDLE
    kernel32.CreateFileW.argtypes = [
        wintypes.LPCWSTR, wintypes.DWORD, wintypes.DWORD, ctypes.c_void_p,
        wintypes.DWORD, wintypes.DWORD, wintypes.HANDLE]
    kernel32.DeviceIoControl.argtypes = [
        wintypes.HANDLE, wintypes.DWORD, ctypes.c_void_p, wintypes.DWORD,
        ctypes.c_void_p, wintypes.DWORD, ctypes.c_void_p, ctypes.c_void_p]
    kernel32.CloseHandle.argtypes = [wintypes.HANDLE]

    def ioctl(handle, code, data, size):
        buffer = ctypes.create_string_buffer(data, size)
        returned = wintypes.DWORD()
        if not kernel32.DeviceIoControl(
                handle, code, buffer, size, buffer, size,
                ctypes.byref(returned), None):
            return None
        return buffer.raw[:returned.value]

    def descriptor(handle, port, kind, index, language, length):
        request = struct.pack("<IBBHHH", port, 0x80, 6,
                              (kind << 8) | index, language, length)
        answer = ioctl(handle, IOCTL_DESCRIPTOR, request, 12 + length)
        return answer[12:] if answer else b""

    keyboards = []
    for path in _hub_paths(setupapi):
        handle = kernel32.CreateFileW(path, 0x40000000, 2, None, 3, 0, None)
        if handle in (None, wintypes.HANDLE(-1).value):
            continue
        try:
            node = ioctl(handle, IOCTL_NODE_INFORMATION, b"", 256)
            if not node or len(node) < 7:
                continue
            for port in range(1, node[6] + 1):
                info = ioctl(handle, IOCTL_CONNECTION_EX,
                             struct.pack("<I", port), 2048)
                if not info or len(info) < 35:
                    continue
                connected = struct.unpack_from("<I", info, 31)[0] == 1
                if not connected or info[24]:      # vacío o es otro hub
                    continue
                head = descriptor(handle, port, 2, 0, 0, 9)
                if len(head) < 4:
                    continue
                total = struct.unpack_from("<H", head, 2)[0]
                interval = keyboard_interval(
                    descriptor(handle, port, 2, 0, 0, total))
                if interval is None:
                    continue
                vid, pid = struct.unpack_from("<HH", info, 12)
                name, string_index = "", info[19]
                if string_index:
                    raw = descriptor(handle, port, 3, string_index, 0x409, 255)
                    name = raw[2:].decode("utf-16-le", "ignore").strip("\0 ")
                keyboards.append(Keyboard(
                    name or "Teclado USB", vid, pid, info[23],
                    effective_hz(info[23], interval)))
        finally:
            kernel32.CloseHandle(handle)
    return keyboards
