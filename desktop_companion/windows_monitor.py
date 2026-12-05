"""Windows foreground process and idle monitor; never reads window titles."""
from __future__ import annotations

import ctypes
import os
from ctypes import wintypes
from pathlib import Path

from .models import Observation

PROCESS_QUERY_LIMITED_INFORMATION = 0x1000


class LASTINPUTINFO(ctypes.Structure):
    _fields_ = [("cbSize", wintypes.UINT), ("dwTime", wintypes.DWORD)]


class WindowsMonitor:
    def __init__(self) -> None:
        if os.name != "nt":
            raise RuntimeError("DeskMate activity collection currently requires Windows 10 or 11.")
        self.user32 = ctypes.WinDLL("user32", use_last_error=True)
        self.kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
        self.user32.GetForegroundWindow.restype = wintypes.HWND
        self.user32.GetWindowThreadProcessId.argtypes = [wintypes.HWND, ctypes.POINTER(wintypes.DWORD)]
        self.user32.GetLastInputInfo.argtypes = [ctypes.POINTER(LASTINPUTINFO)]
        self.user32.GetWindowRect.argtypes = [wintypes.HWND, ctypes.POINTER(wintypes.RECT)]
        self.user32.MonitorFromWindow.argtypes = [wintypes.HWND, wintypes.DWORD]
        self.user32.MonitorFromWindow.restype = wintypes.HANDLE
        self.user32.GetMonitorInfoW.argtypes = [wintypes.HANDLE, ctypes.c_void_p]
        self.kernel32.GetCurrentProcessId.restype = wintypes.DWORD
        self.kernel32.GetTickCount.restype = wintypes.DWORD
        self.kernel32.OpenProcess.argtypes = [wintypes.DWORD, wintypes.BOOL, wintypes.DWORD]
        self.kernel32.OpenProcess.restype = wintypes.HANDLE
        self.kernel32.QueryFullProcessImageNameW.argtypes = [
            wintypes.HANDLE, wintypes.DWORD, wintypes.LPWSTR, ctypes.POINTER(wintypes.DWORD)
        ]
        self.kernel32.CloseHandle.argtypes = [wintypes.HANDLE]
        self.own_pid = self.kernel32.GetCurrentProcessId()

    def observe(self) -> Observation:
        hwnd = self.user32.GetForegroundWindow()
        idle_seconds = self._idle_seconds()
        if not hwnd:
            return Observation(None, idle_seconds=idle_seconds)
        pid = wintypes.DWORD()
        self.user32.GetWindowThreadProcessId(hwnd, ctypes.byref(pid))
        if not pid.value or pid.value == self.own_pid:
            return Observation(None, idle_seconds=idle_seconds)
        path = self._process_path(pid.value)
        if not path:
            return Observation(None, idle_seconds=idle_seconds)
        executable = Path(path).name
        return Observation(executable.lower(), friendly_name(executable), idle_seconds, self._is_fullscreen(hwnd))

    def _process_path(self, pid: int) -> str | None:
        process = self.kernel32.OpenProcess(PROCESS_QUERY_LIMITED_INFORMATION, False, pid)
        if not process:
            return None
        try:
            size = wintypes.DWORD(32768)
            buffer = ctypes.create_unicode_buffer(size.value)
            if not self.kernel32.QueryFullProcessImageNameW(process, 0, buffer, ctypes.byref(size)):
                return None
            return buffer.value
        finally:
            self.kernel32.CloseHandle(process)

    def _is_fullscreen(self, hwnd) -> bool:
        class MONITORINFO(ctypes.Structure):
            _fields_ = [("cbSize",wintypes.DWORD),("rcMonitor",wintypes.RECT),
                        ("rcWork",wintypes.RECT),("dwFlags",wintypes.DWORD)]
        window = wintypes.RECT()
        if not self.user32.GetWindowRect(hwnd,ctypes.byref(window)):
            return False
        monitor = self.user32.MonitorFromWindow(hwnd,2)
        info = MONITORINFO(cbSize=ctypes.sizeof(MONITORINFO))
        if not monitor or not self.user32.GetMonitorInfoW(monitor,ctypes.byref(info)):
            return False
        bounds = info.rcMonitor
        tolerance = 2
        return (abs(window.left-bounds.left) <= tolerance and abs(window.top-bounds.top) <= tolerance and
                abs(window.right-bounds.right) <= tolerance and abs(window.bottom-bounds.bottom) <= tolerance and
                (bounds.right-bounds.left) > 100 and (bounds.bottom-bounds.top) > 100)

    def _idle_seconds(self) -> float:
        info = LASTINPUTINFO(cbSize=ctypes.sizeof(LASTINPUTINFO))
        if not self.user32.GetLastInputInfo(ctypes.byref(info)):
            return 0.0
        # Both values wrap together; unsigned subtraction remains correct across wraparound.
        return ((self.kernel32.GetTickCount() - info.dwTime) & 0xFFFFFFFF) / 1000.0


def friendly_name(executable: str) -> str:
    known = {
        "code.exe": "Visual Studio Code",
        "msedge.exe": "Microsoft Edge",
        "chrome.exe": "Google Chrome",
        "firefox.exe": "Firefox",
        "explorer.exe": "File Explorer",
        "windowsterminal.exe": "Windows Terminal",
        "devenv.exe": "Visual Studio",
        "notepad.exe": "Notepad",
    }
    return known.get(executable.lower(), Path(executable).stem.replace("_", " ").title())
