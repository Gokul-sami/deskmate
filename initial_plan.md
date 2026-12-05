## 1. Product Overview

A lightweight desktop companion that:

- Runs quietly in the background after login.
- Displays a small animated avatar floating above other windows.
- Detects which application is actively being used.
- Records usage sessions and produces daily/weekly summaries.
- Uses deterministic rules and timers rather than an LLM.
- Stores all activity data locally.
- Provides pause, quit, privacy, and data-deletion controls.

The avatar is a companion interface—not something that records your screen, keystrokes, or private communications.

---

## 2. Proposed Tech Stack

| Area | Technology | Reason |
|---|---|---|
| Language | Python 3.12 | Fast development and good Windows integration |
| Avatar and dashboard | PySide6 / Qt 6 | Supports transparent, frameless, always-on-top windows and system trays |
| Active-app detection | `pywin32` | Retrieves the foreground window and owning process on Windows |
| Process metadata | `psutil` | Helps identify executable names and paths |
| Idle detection | Windows `GetLastInputInfo` through `pywin32`/ctypes | Distinguishes active use from an unattended laptop |
| Database | SQLite through Python’s `sqlite3` | Local, reliable, and requires no database server |
| Charts | Qt Charts or lightweight custom Qt widgets | Avoids requiring a browser or web server |
| Configuration | JSON initially | Simple user settings with a small schema |
| Logging | Python rotating file logs | Troubleshooting without unbounded log files |
| Packaging | PyInstaller | Produces a distributable Windows executable |
| Auto-start | Windows Startup shortcut initially | Easy for users to inspect and disable |
| Tests | `pytest` | Unit tests for deterministic tracking and aggregation |

### Why this stack

A single PySide6 process can host both the avatar and tray/dashboard interfaces. Active-window collection can run in a worker thread while the UI remains responsive. SQLite is enough for months or years of compact usage records.

I would **not** introduce Electron, a web server, cloud storage, an LLM, or a full Windows service in the first version.

---

## 3. Application Modules

### A. Background Agent

The central coordinator that starts and stops the other modules.

Responsibilities:

- Load and validate settings.
- Start the activity collector.
- Display the avatar and tray icon.
- Recover cleanly from sleep, resume, and temporary collection errors.
- Save incomplete sessions during shutdown.
- Ensure only one instance runs at a time.

It does not make open-ended decisions. Every behavior follows explicit states and rules.

### B. Active Application Collector

Polls the active foreground application at a fixed interval, initially once per second.

Captures:

- Application identifier, normally the executable name.
- User-friendly application name where available.
- Start and end timestamps.
- Active duration.
- Optional process path for identifying known applications.

Window titles should be **disabled by default**, since they can expose document names, messages, URLs, and other private information.

Collection logic:

1. Read the current foreground window.
2. Resolve its owning process.
3. Check whether the user is idle.
4. If the same app remains active, continue its current session.
5. If the app changes, close the previous session and open a new one.
6. If the user is idle or the session is paused, stop active-time accumulation.

Fixed polling can slightly round session boundaries. One-second polling is a reasonable accuracy/resource tradeoff.

### C. Idle and Session Manager

Converts raw observations into meaningful usage sessions.

Responsibilities:

- Stop counting after a configurable idle threshold, initially five minutes.
- Handle locking, unlocking, sleep, and resume.
- Split sessions across calendar days for accurate daily reports.
- Avoid counting long sleep periods as active usage.
- Merge or discard tiny sessions using explicit, configurable rules.
- Record pause intervals without application data.

### D. Local Storage

A local SQLite database stores application usage and summaries.

Likely entities:

- **Applications:** stable app identifier and display name.
- **Usage sessions:** app, start time, end time, and active duration.
- **Settings:** configurable preferences, if settings are later moved from JSON.
- **Metadata:** schema version and migration status.

Storage features:

- Indexed session timestamps for fast reports.
- Atomic writes to prevent partially saved sessions.
- Schema migrations for future releases.
- Configurable retention, such as keep data for 90 days or forever.
- Export to CSV or JSON.
- A clear **Delete all usage data** action.

The initial design can store completed sessions only, while checkpointing the current session periodically to reduce data loss after a crash.

### E. Floating Avatar

A small transparent frameless window that remains above normal application windows.

Planned behavior:

- Draggable to any screen position.
- Remembers position between launches.
- Supports multiple monitors and resolution changes.
- Displays a small set of looping sprite states:
  - Idle
  - Working
  - Taking a break
  - Paused
  - Sleeping
- Optional periodic animation without connecting activity to every individual app switch.
- Left-click opens a compact status card.
- Right-click opens avatar controls.
- Optional “hide avatar while tracking continues” setting.

The avatar should not steal keyboard focus during ordinary monitoring.

A click-through mode can be considered later, but should not be the only mode because it makes dragging and interaction difficult.

### F. Tray Icon and Quick Controls

The system tray is the reliable control center when the avatar is hidden.

Controls:

- Open dashboard.
- Pause monitoring for 30 minutes, one hour, or until resumed.
- Show or hide the avatar.
- Enable or disable launch at login.
- Open settings.
- Export or delete data.
- Quit completely.

The avatar and tray status must clearly indicate when monitoring is paused.

### G. Dashboard and Reports

A compact desktop window with:

**Today**
- Total active computer time.
- Top applications.
- A timeline of app switches.
- Current tracking or paused status.

**History**
- Daily and weekly totals.
- Per-application usage.
- Bar charts and a simple activity timeline.
- Date filtering.

**Application details**
- Total duration.
- Number of sessions.
- Average session length.
- Recent usage.

The first version should prioritize a small number of readable reports rather than complex analytics.

### H. Settings and Privacy

Settings should include:

- Start with Windows.
- Avatar visibility, size, and position.
- Polling interval, with sensible limits.
- Idle threshold.
- Excluded applications.
- Optional private-mode schedule.
- Data-retention period.
- Whether window titles are collected, defaulting to off.
- Export and deletion controls.

Excluded applications are discarded before being written to the database. The app should avoid collecting browser page URLs, screenshots, audio, keystrokes, clipboard contents, and file contents.

---

## 4. Runtime Architecture

```text
Windows foreground window
          |
          v
Active Application Collector
          |
          v
Idle + Session Manager -------- Pause/Privacy Controls
          |
          v
      SQLite Database
          |
          +--------------------+
          |                    |
          v                    v
 Dashboard/Reports       Avatar State + Tray Status
```

The UI and collector communicate through controlled application events. Database access should be isolated behind a repository layer so collector logic can be tested without the avatar or a real Windows desktop.

---

## 5. Deterministic Behavior

“Deterministic agent” should mean:

- No model-generated monitoring decisions.
- Fixed polling and idle rules.
- Explicit states such as `TRACKING`, `IDLE`, `PAUSED`, and `STOPPED`.
- Predictable avatar animations selected from current state.
- Repeatable report calculations from saved sessions.
- No autonomous control of other applications.
- No hidden network activity.

For example, the avatar can show “Working” after a configurable period of continuous activity and “Break” after inactivity. These are rules, not inferred judgments about productivity.

---

## 6. MVP Feature Set

The first usable release should contain:

1. Background active-application tracking.
2. Idle detection and correct sleep/resume handling.
3. Local SQLite storage.
4. Floating draggable avatar with idle/working/paused states.
5. System tray with pause, resume, dashboard, and quit.
6. Today and seven-day usage summaries.
7. Per-app usage totals.
8. App exclusion list.
9. Data export and complete deletion.
10. Optional launch at login.
11. Basic logging and crash-safe session handling.

---

## 7. Features for Later Versions

These should not delay the MVP:

- Custom avatar artwork and additional animation states.
- Focus goals and scheduled breaks.
- Notification-based break reminders.
- App categories such as development, communication, and entertainment.
- Manual category correction.
- Focus-session timer.
- More detailed historical charts.
- Backup and restore.
- Optional encrypted local database.
- Portable executable and installer.
- macOS/Linux collectors behind the same tracking interface.
- Optional local natural-language summaries, only if explicitly requested later.

Website blocking, screenshots, keystroke logging, and remote monitoring should remain out of scope.

---

## 8. Implementation Phases

### Phase 1: Foundation

- Establish the Python project structure.
- Define configuration, application states, and database schema.
- Create the active-app collector interface and Windows implementation.
- Add deterministic session and idle logic.

### Phase 2: Tracking and Persistence

- Connect the collector to SQLite.
- Implement pause, exclusions, retention, and checkpoints.
- Handle shutdown, lock, sleep, and resume.
- Add aggregation queries for daily and weekly reports.

### Phase 3: Desktop Experience

- Build the transparent avatar.
- Add tray controls and monitoring status.
- Build the dashboard and settings windows.
- Connect avatar states to explicit tracking states.

### Phase 4: Reliability and Packaging

- Add automated tests with simulated app observations and timestamps.
- Test multi-monitor dragging and display changes.
- Measure CPU, memory, and database growth.
- Package with PyInstaller.
- Add launch-at-login support and user documentation.

---

## 9. Testing and Acceptance Criteria

The MVP is ready when:

- App switches produce correctly bounded sessions.
- Idle time is not counted as application use.
- Locking, sleeping, and resuming do not create false usage.
- Pausing stops collection and is visibly indicated.
- Excluded apps never appear in stored usage sessions.
- Daily totals remain correct across midnight.
- Closing and reopening preserves data and avatar position.
- The avatar does not make the UI unresponsive.
- All monitoring stops when the application exits.
- The application works without internet access.
- Background CPU use is near zero between polls.
- Users can export and permanently delete their data.

Core tracking tests should use a fake clock and fake foreground-window provider, making them repeatable without waiting in real time.

---

## 10. Default Decisions for the First Build

Unless you prefer otherwise, I would use:

- **Windows 10/11 only** for the MVP.
- **Python + PySide6**.
- **Local-only storage** with no account or cloud service.
- **Executable names and friendly app names only**, not window titles.
- **One-second polling** and **five-minute idle detection**.
- A **small illustrated 2D avatar**, supplied as transparent PNG/WebP animation frames.
- A **dark, compact dashboard** with daily and weekly views.
- Manual startup during development, followed by an optional startup shortcut.

When you tell me to build, I’ll start with the project foundation and tracking engine, then connect the avatar and dashboard rather than generating everything in one unverified step.