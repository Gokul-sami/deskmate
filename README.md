# DeskMate

DeskMate is a Windows desktop companion that records active application usage and shows a compact floating active-time counter. It is deterministic: fixed polling, explicit tracking states, and configurable idle rules—no AI service and no cloud account.

## Privacy

DeskMate stores executable names and, when browser integration is enabled, the active tab title and URL in a local SQLite database. Background tabs are not logged. It does **not** collect screenshots, keystrokes, audio, clipboard contents, or file contents. It makes no network requests during operation. You can exclude executables, pause monitoring, export your history, and permanently delete it from the dashboard.

## Features

- Fullscreen auto-hide and dashboard Show timer button
- Green below 3 hours, orange from 3–5 hours, red from 5 hours
- Active browser tab title, URL, domain, and active duration
- Per-site 90-minute limits with 5/1-minute warnings and 10-minute repeat allowances

- Compact 190 × 72 px live daily timer with active, idle, and paused states
- Background foreground-app detection and configurable idle timeout
- Daily and seven-day application summaries and recent-session timeline
- Pause for 30 minutes, one hour, or until resumed
- Executable exclusion list and configurable data retention
- Crash-safe current-session checkpoints and sleep/resume gap handling
- Local JSON/CSV export and permanent data deletion
- System tray controls, launch at sign-in enabled by default, and single-instance protection

## Requirements and setup

Windows 10/11 and Python 3.11 or newer are required for the MVP.

```powershell
<<<<<<< HEAD
cd C:\path\to\deskmate
=======
cd C:\Users\gokul\Documents\VScode\desktop_bot
>>>>>>> d7d7618550e0ec6ac96f57e73002db29f1bfe091
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -e '.[dev]'
.\.venv\Scripts\pythonw.exe run.py
```

For a normal runtime-only installation inside that environment, use `.\.venv\Scripts\python.exe -m pip install .`. After activation, `deskmate` or `python -m desktop_companion` also starts the app. Closing the dashboard does not quit monitoring; use **Quit DeskMate** in the tray or timer menu.

## Controls

- **Click the timer:** open the dashboard.
- **Drag the timer:** reposition it; the position is saved.
- **Right-click the timer:** dashboard, pause/resume, hide, or quit.
- **Tray icon:** dashboard, timed pause, timer visibility, settings, or quit.
- **Settings:** polling interval, idle threshold, timer size, exclusions, retention, and startup.

Excluded values are executable names such as `private.exe`, separated by commas. Matching is case-insensitive. A new exclusion applies on the next poll; existing historical records remain until you delete them.

## Local data

Data is stored in `%LOCALAPPDATA%\DeskMate` on Windows:

- `activity.db`: usage history
- `settings.json`: preferences
- `deskmate.log`: rotating diagnostics, without window titles
- `deskmate.lock`: active-instance lock

For portable testing, set `DESKMATE_DATA_DIR` to another directory before launching.

## Tests

```powershell
.\.venv\Scripts\python.exe -m pytest
```

The core tests use supplied timestamps and observations, so no real desktop activity is required. GUI smoke tests can be run on Windows without opening a visible session:

```powershell
$env:QT_QPA_PLATFORM = 'offscreen'
$env:DESKMATE_DATA_DIR = Join-Path $env:TEMP 'deskmate-smoke'
.\.venv\Scripts\python.exe -c "from PySide6.QtWidgets import QApplication; from desktop_companion.avatar import AvatarWindow; a=QApplication([]); w=AvatarWindow(); w.show(); a.processEvents(); print('Avatar smoke test passed'); w.close()"
```

## Build a standalone executable

```powershell
.\.venv\Scripts\python.exe -m pip install '.[build]'
.\.venv\Scripts\pyinstaller.exe --noconfirm DeskMate.spec
.\dist\DeskMate\DeskMate.exe
```

Launch-at-login creates a per-user `HKCU\Software\Microsoft\Windows\CurrentVersion\Run\DeskMate` entry only when enabled. Disable it in DeskMate settings to remove it.

## Current limitations

- Activity collection and launch-at-login currently target Windows only.
- One-second polling rounds app-switch boundaries by up to approximately one polling interval.
- Completed sessions appear in reports immediately; the dashboard table counts completed sessions; the floating counter also includes the current session.
- Protected processes that deny process-name access cannot be identified and are treated as inactive.

## Browser extension setup

Firefox native messaging is registered by the development installer. Open `about:debugging#/runtime/this-firefox`, choose **Load Temporary Add-on**, and select:

<<<<<<< HEAD
`C:\path\to\deskmate\browser_extension\firefox\manifest.json`
=======
`C:\Users\gokul\Documents\VScode\desktop_bot\browser_extension\firefox\manifest.json`
>>>>>>> d7d7618550e0ec6ac96f57e73002db29f1bfe091

For Chrome or Edge, open the browser extensions page, enable Developer Mode, choose **Load unpacked**, and select the corresponding folder under `dist\DeskMate\browser_extension`. Copy the resulting extension ID, then run:

```powershell
.\.venv\Scripts\python.exe install_browser_integration.py --browser chrome --extension-id YOUR_EXTENSION_ID
```

Use `--browser edge` or `--browser opera` for those browsers. Restart the browser after registration. Active-tab history appears in the dashboard **Active tabs** tab. Limited sites default to YouTube, Instagram, TikTok, Facebook, Reddit, and X/Twitter; edit the comma-separated list in Settings.

At 85 and 89 active minutes, DeskMate sends browser warnings. At 90 minutes it redirects the active tab to the configured Hugging Face learning page. Reopening a limited site allows another 10 active minutes, followed by another redirect. Idle/background time does not count, and limits reset at midnight.