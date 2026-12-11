"""The desktop icon of a clone (TASK-129): one click opens MyScribe.

Releases ship their own icon (the Windows installer, the Mac app, the
AppImage). A clone has none, and a user who has to remember `127.0.0.1:4242`
and the command that starts it has not been helped. Two commands:

    python -m scribe.desktop open [--port N]    what the icon runs
    python -m scribe.desktop install [--port N] make the icon
    python -m scribe.desktop remove             take exactly that icon away

`open` asks `/health`. A MyScribe that answers gets the browser, nothing
else. Nothing answering means the app is started detached - the same
`python -m scribe --no-browser --port N` the `scripts/start.*` doors run -
and the browser opens once `/health` answers. A start that never comes up
says so in a dialog and opens nothing: an icon that does nothing is the worst
answer.

`install` writes into this user's own profile, nothing that needs an
administrator: a `.lnk` on the desktop and in the Start menu (Windows), a
`.desktop` entry in `~/.local/share/applications` (Linux), a bundle in
`~/Applications` (macOS). The port is baked in, so a clone on 4299 has an
icon for 4299. The icon names this checkout's own python by absolute path;
moving the checkout means installing again.

Run for real: Windows, and the Linux Exec line (Ubuntu in WSL, no desktop, no
browser). The macOS bundle is built from Apple's bundle format and has been
checked on what it writes, not on a Mac.
"""

from __future__ import annotations

import argparse
import json
import os
import plistlib
import shlex
import socket
import struct
import subprocess
import sys
import time
import urllib.request
import webbrowser
import zlib
from pathlib import Path
from typing import Callable

HOST = "127.0.0.1"
DEFAULT_PORT = 4242
NAME = "MyScribe"
# What a release launcher tells the app about itself (scribe.autostart).
# A release has its own icon; this one is for a clone.
LAUNCHER_VARIABLE = "MYSCRIBE_LAUNCHER"
REPO = Path(__file__).resolve().parent.parent
START_WAIT = 90.0
"""How long `open` waits for a start it began. A cold start of the app is
well under ten seconds; a machine busy loading models is slower."""
POLL = 0.25
BUNDLE_ID = "io.github.rvdbreemen.myscribe.shortcut"


class NothingToStart(RuntimeError):
    """This machine holds nothing that would still be right when clicked."""


def url_for(port: int) -> str:
    return f"http://{HOST}:{port}/"


# --- open --------------------------------------------------------------------------


def running(port: int, timeout: float = 1.0) -> bool:
    """True when what answers /health is MyScribe: ok and a version. A router
    admin page or another app on the port is not."""
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
    try:
        with opener.open(f"http://{HOST}:{port}/health", timeout=timeout) as response:
            data = json.loads(response.read(65536).decode("utf-8"))
    except (OSError, ValueError):
        return False
    return isinstance(data, dict) and data.get("ok") is True and "version" in data


def spawn_command(port: int) -> list[str]:
    return [sys.executable, "-m", "scribe", "--no-browser", "--port", str(port)]


def spawn(port: int) -> None:
    """Start the app detached, from the checkout, with no console."""
    log = None
    try:
        from scribe import paths

        directory = Path(paths.DATA_DIR) / "logs"
        directory.mkdir(parents=True, exist_ok=True)
        log = open(directory / "desktop-start.log", "ab")
    except Exception:
        log = None
    sink = log if log is not None else subprocess.DEVNULL
    options: dict = {"cwd": str(REPO), "stdin": subprocess.DEVNULL, "stdout": sink, "stderr": sink}
    if sys.platform == "win32":
        options["creationflags"] = (
            subprocess.DETACHED_PROCESS | subprocess.CREATE_NEW_PROCESS_GROUP | subprocess.CREATE_NO_WINDOW
        )
    else:
        options["start_new_session"] = True
    try:
        subprocess.Popen(spawn_command(port), **options)
    finally:
        if log is not None:
            log.close()


def tell(text: str) -> None:
    """A sentence for somebody who clicked an icon and has no console."""
    try:
        if sys.platform == "win32":
            import ctypes

            ctypes.windll.user32.MessageBoxW(None, text, NAME, 0x10)
            return
        if sys.platform == "darwin":
            script = f"display dialog {json.dumps(text)} with title {json.dumps(NAME)} buttons {{\"OK\"}}"
            subprocess.run(["osascript", "-e", script], check=False, timeout=120)
            return
        for argv in (["zenity", "--error", "--title", NAME, "--text", text], ["notify-send", NAME, text]):
            try:
                subprocess.run(argv, check=False, timeout=120)
                return
            except FileNotFoundError:
                continue
    except Exception:
        pass
    print(text, file=sys.stderr)


def open_app(
    port: int = DEFAULT_PORT,
    *,
    spawn: Callable[[int], None] = spawn,
    browser: Callable[[str], object] = webbrowser.open,
    say: Callable[[str], None] = tell,
    wait: float = START_WAIT,
    poll: float = POLL,
) -> int:
    """The icon's whole job. 0 when the browser was opened, 1 when it was not."""
    if not running(port):
        _refuse_a_foreign_listener(port, say)
        spawn(port)
        deadline = time.monotonic() + wait
        while not running(port, timeout=0.5):
            if time.monotonic() >= deadline:
                say(
                    f"MyScribe did not come up on {url_for(port)} within {wait:g} s. "
                    "Start it from a terminal (python -m scribe) to see why."
                )
                return 1
            time.sleep(poll)
    browser(url_for(port))
    return 0


def _refuse_a_foreign_listener(port: int, say: Callable[[str], None]) -> None:
    """Something that is not MyScribe holds the port: starting would fail on a
    bind and the user would wait the whole timeout to hear it."""
    with socket.socket() as probe:
        probe.settimeout(0.3)
        if probe.connect_ex((HOST, port)) == 0:
            say(f"Port {port} is in use by something that is not MyScribe. Install the icon again with --port <free port>.")
            raise SystemExit(1)


# --- install -----------------------------------------------------------------------


def refusal(environ: dict | None = None) -> str | None:
    environ = os.environ if environ is None else environ
    if environ.get(LAUNCHER_VARIABLE):
        return "This MyScribe is a release and already has its own icon (Start menu, Applications or the AppImage)."
    return None


def _png(size: int = 256) -> bytes:
    """The icon: a dark tile with five bars, a waveform. Drawn here because a
    designed one does not exist yet (the release's AppImage has a plain
    square for the same reason)."""
    background, ink = (28, 36, 54, 255), (120, 200, 255, 255)
    heights = (0.25, 0.55, 0.8, 0.45, 0.3)
    rows = bytearray()
    unit = size / 11
    for y in range(size):
        rows.append(0)
        for x in range(size):
            column = int(x // unit)
            lit = False
            if column % 2 == 1 and 1 <= column <= 9:
                half = heights[(column - 1) // 2] * size / 2
                lit = abs(y - size / 2) <= half
            rows += bytes(ink if lit else background)

    def chunk(tag: bytes, data: bytes) -> bytes:
        return struct.pack(">I", len(data)) + tag + data + struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF)

    return (
        b"\x89PNG\r\n\x1a\n"
        + chunk(b"IHDR", struct.pack(">IIBBBBB", size, size, 8, 6, 0, 0, 0))
        + chunk(b"IDAT", zlib.compress(bytes(rows), 9))
        + chunk(b"IEND", b"")
    )


def _ico(png: bytes) -> bytes:
    """An .ico holding one PNG, which Windows has read since Vista. Width and
    height 0 mean 256."""
    header = struct.pack("<HHH", 0, 1, 1)
    entry = struct.pack("<BBBBHHII", 0, 0, 0, 0, 1, 32, len(png), 22)
    return header + entry + png


def _open_args(port: int) -> list[str]:
    return ["-m", "scribe.desktop", "open", "--port", str(port)]


def install(
    platform: str = sys.platform,
    *,
    port: int = DEFAULT_PORT,
    home: Path | None = None,
    environ: dict | None = None,
    run: Callable = subprocess.run,
) -> list[Path]:
    """Write the icon for `platform`; return every path written."""
    environ = os.environ if environ is None else environ
    home = Path.home() if home is None else Path(home)
    if platform == "win32":
        return _install_windows(port, home, environ, run)
    if platform == "darwin":
        return _install_macos(port, home)
    return _install_linux(port, home)


def _install_linux(port: int, home: Path) -> list[Path]:
    icon = home / ".local" / "share" / "icons" / "myscribe.png"
    icon.parent.mkdir(parents=True, exist_ok=True)
    icon.write_bytes(_png())
    entry = home / ".local" / "share" / "applications" / "myscribe.desktop"
    entry.parent.mkdir(parents=True, exist_ok=True)
    # The Exec key is split by the desktop-entry rules: a quoted word keeps its
    # spaces, so the checkout's python is quoted whatever it is called.
    quoted = [f'"{sys.executable}"'] + [shlex.quote(a) for a in _open_args(port)]
    entry.write_text(
        "[Desktop Entry]\nType=Application\n"
        f"Name={NAME}\nComment=Open MyScribe, starting it first when it is not running\n"
        f"Exec={' '.join(quoted)}\nPath={REPO}\nIcon={icon}\n"
        "Categories=AudioVideo;Audio;\nTerminal=false\n",
        encoding="utf-8",
    )
    entry.chmod(0o755)
    desktop = home / "Desktop"
    written = [icon, entry]
    if desktop.is_dir():
        copy = desktop / "MyScribe.desktop"
        copy.write_bytes(entry.read_bytes())
        copy.chmod(0o755)
        written.append(copy)
    return written


def _install_macos(port: int, home: Path) -> list[Path]:
    app = home / "Applications" / f"{NAME}.app"
    macos = app / "Contents" / "MacOS"
    resources = app / "Contents" / "Resources"
    macos.mkdir(parents=True, exist_ok=True)
    resources.mkdir(parents=True, exist_ok=True)
    (resources / "myscribe.png").write_bytes(_png())
    binary = macos / NAME
    binary.write_text(
        "#!/bin/sh\n"
        f"cd {shlex.quote(str(REPO))} || exit 1\n"
        f"exec {shlex.quote(sys.executable)} {' '.join(shlex.quote(a) for a in _open_args(port))}\n",
        encoding="utf-8",
    )
    binary.chmod(0o755)
    (app / "Contents" / "Info.plist").write_bytes(
        plistlib.dumps(
            {
                "CFBundleName": NAME,
                "CFBundleDisplayName": NAME,
                "CFBundleIdentifier": BUNDLE_ID,
                "CFBundleExecutable": NAME,
                "CFBundlePackageType": "APPL",
                "CFBundleShortVersionString": "1",
                "LSUIElement": True,
            }
        )
    )
    return [app]


WINDOWS_SCRIPT = r"""
$ErrorActionPreference = 'Stop'
$shell = New-Object -ComObject WScript.Shell
foreach ($place in @([Environment]::GetFolderPath('Desktop'), [Environment]::GetFolderPath('Programs'))) {
    $link = $shell.CreateShortcut((Join-Path $place 'MyScribe.lnk'))
    $link.TargetPath = $env:MYSCRIBE_TARGET
    $link.Arguments = $env:MYSCRIBE_ARGUMENTS
    $link.WorkingDirectory = $env:MYSCRIBE_WORKDIR
    $link.IconLocation = $env:MYSCRIBE_ICON
    $link.Description = 'Open MyScribe, starting it first when it is not running'
    $link.Save()
    Write-Output $link.FullName
}
"""


def _install_windows(port: int, home: Path, environ: dict, run: Callable) -> list[Path]:
    # pythonw, not python: a console window would flash on every click.
    pythonw = Path(sys.executable).with_name("pythonw.exe")
    if not pythonw.is_file():
        raise NothingToStart(f"No pythonw.exe beside {sys.executable}: run this with the checkout's .venv python.")
    base = Path(environ.get("LOCALAPPDATA") or home / "AppData" / "Local") / "MyScribe-shortcut"
    base.mkdir(parents=True, exist_ok=True)
    icon = base / "myscribe.ico"
    icon.write_bytes(_ico(_png()))
    env = dict(environ)
    env.update(
        MYSCRIBE_TARGET=str(pythonw),
        MYSCRIBE_ARGUMENTS=subprocess.list2cmdline(_open_args(port)),
        MYSCRIBE_WORKDIR=str(REPO),
        MYSCRIBE_ICON=str(icon),
    )
    done = run(
        ["powershell", "-NoProfile", "-NonInteractive", "-ExecutionPolicy", "Bypass", "-Command", WINDOWS_SCRIPT],
        env=env, capture_output=True, text=True, timeout=60, check=True,
    )
    links = [Path(line.strip()) for line in (done.stdout or "").splitlines() if line.strip()]
    return [icon, *links]


def remove(platform: str = sys.platform, *, home: Path | None = None, environ: dict | None = None) -> list[Path]:
    """Delete what `install` writes; return what was there. A second call
    finds nothing and is not an error."""
    environ = os.environ if environ is None else environ
    home = Path.home() if home is None else Path(home)
    if platform == "win32":
        base = Path(environ.get("LOCALAPPDATA") or home / "AppData" / "Local") / "MyScribe-shortcut"
        places = [base / "myscribe.ico"] + _windows_links(environ)
    elif platform == "darwin":
        places = [home / "Applications" / f"{NAME}.app"]
    else:
        places = [
            home / ".local/share/applications/myscribe.desktop",
            home / ".local/share/icons/myscribe.png",
            home / "Desktop" / "MyScribe.desktop",
        ]
    gone = []
    for path in places:
        if path.is_dir():
            import shutil

            shutil.rmtree(path)
            gone.append(path)
        elif path.exists():
            path.unlink()
            gone.append(path)
    return gone


def _windows_links(environ: dict) -> list[Path]:
    script = "[Environment]::GetFolderPath('Desktop'); [Environment]::GetFolderPath('Programs')"
    done = subprocess.run(["powershell", "-NoProfile", "-Command", script], capture_output=True, text=True, timeout=30)
    return [Path(line.strip()) / "MyScribe.lnk" for line in done.stdout.splitlines() if line.strip()]


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="python -m scribe.desktop", description="The desktop icon of a clone")
    parser.add_argument("action", choices=("open", "install", "remove"))
    parser.add_argument("--port", type=int, default=DEFAULT_PORT)
    args = parser.parse_args(argv)
    if args.action == "open":
        return open_app(args.port)
    if args.action == "remove":
        for path in remove():
            print(f"removed {path}")
        return 0
    reason = refusal()
    if reason:
        print(reason)
        return 1
    try:
        for path in install(port=args.port):
            print(f"wrote {path}")
    except (NothingToStart, subprocess.SubprocessError) as error:
        print(f"Could not make the icon: {error}")
        return 1
    print(f"Click MyScribe: it opens {url_for(args.port)}, starting the app first when needed.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
