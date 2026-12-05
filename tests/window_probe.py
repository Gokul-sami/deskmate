import ctypes
from ctypes import wintypes
from desktop_companion.windows_monitor import WindowsMonitor
class MI(ctypes.Structure):
    _fields_=[('cbSize',wintypes.DWORD),('rcMonitor',wintypes.RECT),('rcWork',wintypes.RECT),('dwFlags',wintypes.DWORD)]
m=WindowsMonitor(); hwnd=m.user32.GetForegroundWindow(); rect=wintypes.RECT(); m.user32.GetWindowRect(hwnd,ctypes.byref(rect)); monitor=m.user32.MonitorFromWindow(hwnd,2); info=MI(cbSize=ctypes.sizeof(MI)); m.user32.GetMonitorInfoW(monitor,ctypes.byref(info))
print('window',rect.left,rect.top,rect.right,rect.bottom)
print('monitor',info.rcMonitor.left,info.rcMonitor.top,info.rcMonitor.right,info.rcMonitor.bottom)
print('work',info.rcWork.left,info.rcWork.top,info.rcWork.right,info.rcWork.bottom)
print('observation',m.observe())
