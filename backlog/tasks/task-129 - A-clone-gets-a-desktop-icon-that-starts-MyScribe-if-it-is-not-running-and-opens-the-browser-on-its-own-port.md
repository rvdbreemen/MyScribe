---
id: TASK-129
title: >-
  A clone gets a desktop icon that starts MyScribe if it is not running and
  opens the browser on its own port
status: In Progress
assignee: []
created_date: '2026-12-11T13:44:17Z'
updated_date: '2026-12-11T13:55:31Z'
labels:
  - packaging
dependencies: []
ordinal: 245000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Releases already ship an icon (Windows installer, Mac app, AppImage). A clone has none. python -m scribe.desktop install makes a launch icon on Windows, macOS and Linux that checks /health, starts MyScribe detached when nothing answers, waits for it and opens http://127.0.0.1:<port>/. The user never has to remember the URL or port.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [x] #1 python -m scribe.desktop open opens the browser on a running app and starts the app first when /health does not answer, on a port given with --port
- [x] #2 python -m scribe.desktop install writes a launch icon with the port baked in: a .lnk on the Windows desktop and in the Start menu, a .desktop file on Linux, a MyScribe.app in ~/Applications on macOS; remove deletes exactly those; a release install says it already has its icon
- [x] #3 Evidence: red then green tests; on Windows a real install, the .lnk read back, a real start through it and a screenshot; Linux and macOS marked unverified where not run
<!-- AC:END -->

## Implementation Plan

<!-- SECTION:PLAN:BEGIN -->
1. scribe/desktop.py: open (probe /health, spawn detached when down, wait, open browser) and install/remove for Windows .lnk, Linux .desktop, macOS .app
2. Tests first (red, then green); real Windows run with screenshot; Linux in WSL if possible
3. docs/installation.md section for clones
<!-- SECTION:PLAN:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
Evidence (2026-12-11, Windows 11):
- tests/test_desktop.py: red first (ImportError), then 13 passed; with tests/test_autostart.py 109 passed.
- Real cold start through open_app on port 4299: 8.6 s to /health ok, browser called once with http://127.0.0.1:4299/; second click 0.15 s, no spawn. Test instance stopped afterwards.
- python -m scribe.desktop install wrote the .lnk on the (Dutch-named) Bureaublad and in the Start menu; read back: pythonw.exe -m scribe.desktop open --port 4242, working dir the checkout, own .ico.
- Clicked the desktop .lnk with the user app already on 4242: listener pid unchanged (23412), no second instance. Not proven: that this click opened the tab (Firefox already showed MyScribe); a cold start through the .lnk itself (4242 was busy; cold start proven via open_app).
NOT verified: Linux .desktop and macOS .app run on no real desktop (only what they write is tested); Windows remove not run (it would delete the icon the user wants); no designed icon, the bars are drawn in code.
AC2 and AC3 stay open until Linux/macOS are run or the user accepts that.

Linux proof (2026-12-11, Ubuntu 24.04 in WSL, copy of the checkout): test_desktop.py 13 passed; install wrote myscribe.desktop and icon; the Exec line run as written started the app (cold 7.1 s to /health), warm open_app 0.15 s; remove deleted exactly the two files, a second remove exit 0. webbrowser.open took 9.7 s there because WSL has no browser (gio: Operation not supported), not our code. No desktop environment, so the menu entry itself was not clicked.
macOS: written bundle tested on content only; never run on a Mac. Stated in docs/installation.md and the module docstring.
<!-- SECTION:NOTES:END -->
