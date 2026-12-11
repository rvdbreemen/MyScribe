"""The desktop icon of a clone (TASK-129): `open` finds or starts the app and
opens the browser on its own port; `install` writes one icon per OS.

`open` runs against a real HTTP server answering /health, no mock of the
network. The icon writers are tested on what they write; whether an OS
honours it is a separate, stated proof (see the task notes).
"""

from __future__ import annotations

import http.server
import json
import socket
import threading
from pathlib import Path

import pytest

from scribe import desktop


def _free_port() -> int:
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        return sock.getsockname()[1]


class _Health(http.server.BaseHTTPRequestHandler):
    body = json.dumps({"ok": True, "version": "9.9.9"}).encode()

    def do_GET(self):
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.end_headers()
        self.wfile.write(self.body)

    def log_message(self, *args):
        pass


@pytest.fixture
def serving():
    """A server that answers /health like MyScribe; yields its port."""
    server = http.server.HTTPServer(("127.0.0.1", 0), _Health)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    yield server.server_address[1]
    server.shutdown()
    server.server_close()


def test_running_is_true_for_something_that_answers_like_myscribe(serving):
    assert desktop.running(serving) is True


def test_running_is_false_on_a_closed_port():
    assert desktop.running(_free_port(), timeout=0.3) is False


def test_running_is_false_for_a_server_that_is_not_myscribe():
    class Other(_Health):
        body = b"<html>router admin</html>"

    server = http.server.HTTPServer(("127.0.0.1", 0), Other)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    try:
        assert desktop.running(server.server_address[1]) is False
    finally:
        server.shutdown()
        server.server_close()


def test_open_on_a_running_app_opens_the_browser_and_starts_nothing(serving):
    opened, spawned = [], []
    code = desktop.open_app(serving, spawn=spawned.append, browser=opened.append, say=lambda t: None)
    assert code == 0
    assert opened == [f"http://127.0.0.1:{serving}/"]
    assert spawned == []


def test_open_starts_the_app_when_nothing_answers_then_opens_the_browser():
    port = _free_port()
    opened, spawned = [], []
    servers = []

    def spawn(p):
        spawned.append(p)
        server = http.server.HTTPServer(("127.0.0.1", p), _Health)
        threading.Thread(target=server.serve_forever, daemon=True).start()
        servers.append(server)

    try:
        code = desktop.open_app(port, spawn=spawn, browser=opened.append, say=lambda t: None, wait=10, poll=0.05)
    finally:
        for server in servers:
            server.shutdown()
            server.server_close()
    assert code == 0
    assert spawned == [port]
    assert opened == [f"http://127.0.0.1:{port}/"]


def test_open_says_so_and_opens_nothing_when_the_app_never_comes_up():
    port = _free_port()
    opened, said = [], []
    code = desktop.open_app(port, spawn=lambda p: None, browser=opened.append, say=said.append, wait=0.4, poll=0.05)
    assert code == 1
    assert opened == []
    assert said and str(port) in said[0]


def test_spawn_command_runs_the_app_without_a_browser_on_the_given_port():
    command = desktop.spawn_command(4299)
    assert command[1:] == ["-m", "scribe", "--no-browser", "--port", "4299"]


# --- install -----------------------------------------------------------------------


def test_install_refuses_inside_a_release():
    reason = desktop.refusal({desktop.LAUNCHER_VARIABLE: "/x/MyScribe"})
    assert reason and "already" in reason


def test_install_on_linux_writes_a_desktop_entry_that_opens_through_this_python(tmp_path):
    written = desktop.install("linux", port=4299, home=tmp_path, environ={})
    entry = tmp_path / ".local" / "share" / "applications" / "myscribe.desktop"
    assert entry in written
    text = entry.read_text(encoding="utf-8")
    assert "[Desktop Entry]" in text and "Name=MyScribe" in text
    assert "Terminal=false" in text
    exec_line = next(line for line in text.splitlines() if line.startswith("Exec="))
    assert "-m scribe.desktop open --port 4299" in exec_line
    assert f'"{desktop.sys.executable}"' in exec_line
    assert next(line for line in text.splitlines() if line.startswith("Icon=")).endswith(".png")
    assert Path(next(line for line in text.splitlines() if line.startswith("Icon="))[5:]).is_file()


def test_remove_on_linux_deletes_exactly_what_install_wrote(tmp_path):
    written = desktop.install("linux", home=tmp_path, environ={})
    removed = desktop.remove("linux", home=tmp_path, environ={})
    assert set(removed) == set(written)
    assert not any(path.exists() for path in written)
    assert desktop.remove("linux", home=tmp_path, environ={}) == []


def test_install_on_macos_writes_an_app_bundle_whose_binary_runs_this_python(tmp_path):
    written = desktop.install("darwin", port=4299, home=tmp_path, environ={})
    app = tmp_path / "Applications" / "MyScribe.app"
    assert app in written
    binary = app / "Contents" / "MacOS" / "MyScribe"
    script = binary.read_text(encoding="utf-8")
    assert script.startswith("#!/bin/sh")
    assert "-m scribe.desktop open --port 4299" in script
    if desktop.sys.platform != "win32":  # NTFS has no execute bit to read back
        assert binary.stat().st_mode & 0o111
    assert b"CFBundleExecutable" in (app / "Contents" / "Info.plist").read_bytes()


def test_a_path_with_a_space_survives_in_the_linux_exec_line(tmp_path, monkeypatch):
    monkeypatch.setattr(desktop.sys, "executable", "/home/a b/.venv/bin/python")
    desktop.install("linux", home=tmp_path, environ={})
    text = (tmp_path / ".local/share/applications/myscribe.desktop").read_text(encoding="utf-8")
    assert '"/home/a b/.venv/bin/python"' in text


def test_install_without_a_checkout_python_is_refused_on_windows_without_pythonw(tmp_path, monkeypatch):
    monkeypatch.setattr(desktop.sys, "executable", str(tmp_path / "python.exe"))
    with pytest.raises(desktop.NothingToStart):
        desktop.install("win32", home=tmp_path, environ={}, run=lambda *a, **k: None)
