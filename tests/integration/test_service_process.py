"""The service as a real process: found, started, replaced, killed."""

import os
import signal
import stat
import subprocess
import sys
import threading
import time
from collections.abc import Iterator
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path

import pytest
from filelock import FileLock

from recitara import __version__
from recitara.client import Client, ServiceGoneError, connect
from recitara.contract.address import Address
from recitara.contract.errors import BusyError
from recitara.contract.keys import to_header
from recitara.paths import address_file, logs_dir

BOOK = "CHAPTER I\n\n“Who is there?” said Alice.\n\nNobody answered.\n"


@pytest.fixture(autouse=True)
def no_real_service() -> None:
    """Here it is meant."""


@pytest.fixture(autouse=True)
def home(tmp_path: Path, monkeypatch) -> Iterator[Path]:
    monkeypatch.setenv("RECITARA_HOME", str(tmp_path / "home"))
    yield tmp_path / "home"
    try:
        connect(start=False).quit(stop_work=True)
    except ServiceGoneError:
        return
    until_gone()


def until_gone() -> None:
    for _ in range(300):
        try:
            connect(start=False).close()
        except ServiceGoneError:
            return
        time.sleep(0.05)
    raise AssertionError("the service is still there")


def test_the_first_client_starts_it_and_the_next_one_finds_it(home: Path, monkeypatch) -> None:
    monkeypatch.setenv("OPENAI_API_KEY", "sk-secret")
    monkeypatch.chdir(home.parent)
    monkeypatch.setenv("RECITARA_HOME", "home")  # Relative to here, not to where it runs.
    (home.parent / "json.py").write_text("raise RuntimeError('a stranger')")
    with pytest.raises(ServiceGoneError, match="is not running"):
        connect(start=False)
    first = connect()
    address = Address.model_validate_json(address_file().read_bytes())
    assert (first.health().version, first.health().pid) == (__version__, address.pid)
    assert connect().health().pid == address.pid
    # The key comes along with a request, but is nowhere else.
    providers = {provider.id: provider for provider in first.providers()}
    assert providers["openai"].configured
    monkeypatch.delenv("OPENAI_API_KEY")
    providers = {provider.id: provider for provider in connect().providers()}
    assert not providers["openai"].configured
    if sys.platform == "linux":
        assert b"sk-secret" not in Path(f"/proc/{address.pid}/environ").read_bytes()
        assert os.getsid(address.pid) == address.pid  # Ctrl+C here is not for it.
    if os.name == "posix":
        assert stat.S_IMODE(address_file().stat().st_mode) == 0o600
    assert address.token not in (logs_dir() / "recitara.log").read_text()
    assert address.token not in repr(address)
    first.quit()
    until_gone()
    assert not address_file().exists()


def test_two_clients_at_the_same_moment_start_one_service() -> None:
    found: list[Client] = []
    threads = [threading.Thread(target=lambda: found.append(connect())) for _ in range(3)]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join()
    assert len({client.health().pid for client in found}) == 1


def at_work(client: Client, folder: Path) -> tuple[str, str]:
    """Start something that takes for ever: questions that nobody answers."""
    book = folder / "book.txt"
    book.write_text(BOOK, encoding="utf-8")
    project = client.create_project([book]).project.id
    job = client.analyse(project, provider="relay").id
    for state in client.follow(job):
        if state.question:
            break
    return project, job


def test_after_a_crash_the_next_request_starts_another(tmp_path: Path) -> None:
    client = connect()
    old = client.health().pid
    project, job = at_work(client, tmp_path)
    kill(old)
    assert address_file().exists()  # What it left behind is no proof that it runs.
    with pytest.raises(ServiceGoneError):
        connect(start=False)
    assert client.job(job).interrupted
    assert client.health().pid != old
    assert client.finish(client.analyse(project, provider="none").id).state == "succeeded"


def test_whoever_got_the_port_of_a_crashed_service_hears_no_secrets(monkeypatch) -> None:
    heard: list[str] = []

    class Stranger(BaseHTTPRequestHandler):
        """Finds everything all right, as a web server with one page for all addresses does."""

        def do_GET(self) -> None:
            heard.append(str(self.headers))
            self.send_response(200)
            self.send_header("X-Recitara-Proof", "trust me")
            self.end_headers()

        def log_message(self, *_: object) -> None:
            """Say nothing."""

    monkeypatch.setenv("OPENAI_API_KEY", "sk-secret")
    keys = to_header({"OPENAI_API_KEY": "sk-secret"})
    with HTTPServer(("127.0.0.1", 0), Stranger) as server:
        threading.Thread(target=server.serve_forever, daemon=True).start()
        old = Address(pid=1, port=server.server_port, token="old-token", version=__version__)
        address_file().parent.mkdir()
        address_file().write_text(old.model_dump_json())
        with pytest.raises(ServiceGoneError, match="is not running"):
            connect(start=False)
        ours = connect()  # The stranger does not stand in the way of a new one.
        assert ours.health().pid != old.pid
        server.shutdown()
    assert heard
    assert not any(secret in said for said in heard for secret in ("old-token", keys))


def test_another_version_makes_room_unless_it_is_at_work(tmp_path: Path, monkeypatch) -> None:
    old = connect()
    address = Address.model_validate_json(address_file().read_bytes())
    _, job = at_work(old, tmp_path)
    monkeypatch.setattr("recitara.client.starting.__version__", "99.0")
    # There is no version 99 to start, but this is where it would happen.
    monkeypatch.setattr("recitara.client.starting._start", lambda: address)
    with pytest.raises(BusyError, match=r"still version .* reading “book”.* recitara service stop"):
        connect()
    old.cancel(job)
    assert old.finish(job).state == "cancelled"
    connect().close()
    until_gone()


@pytest.mark.skipif(sys.platform == "win32", reason="Ctrl+C cannot be sent to one process there")
def test_ctrl_c_in_a_terminal_stops_the_job_and_not_the_service(tmp_path: Path) -> None:
    client = connect()
    book = tmp_path / "book.txt"
    book.write_text(BOOK, encoding="utf-8")
    project = client.create_project([book]).project.id
    command = [sys.executable, "-m", "recitara", "analyse", project, "--llm", "relay"]
    terminal = subprocess.Popen(command, stderr=subprocess.PIPE, text=True)
    while not (jobs := client.jobs()) or jobs[0].question is None:
        assert terminal.poll() is None
        time.sleep(0.05)
    terminal.send_signal(signal.SIGINT)
    _, said = terminal.communicate(timeout=20)
    assert (terminal.returncode, "Run the same command again" in said) == (130, True)
    assert client.job(jobs[0].id).state == "cancelled"


def test_small_commands_do_not_start_the_service() -> None:
    for arguments in (["--help"], ["jobs"], ["jobs", "--json"], ["service"], ["service", "stop"]):
        command = [sys.executable, "-m", "recitara", *arguments]
        subprocess.run(command, check=True, capture_output=True)
    assert not address_file().exists()


def test_a_start_that_fails_says_why(home: Path, monkeypatch) -> None:
    home.mkdir()
    (home / "projects").mkdir()
    (home / "jobs.json").mkdir()  # Cannot be written.
    with pytest.raises(ServiceGoneError, match=r"did not start.*service-output\.log"):
        connect()


def test_a_start_that_is_held_up_by_another_says_so(home: Path, monkeypatch) -> None:
    monkeypatch.setattr("recitara.client.starting._START_S", 0.1)
    monkeypatch.setattr("recitara.client.starting._STOP_S", 0.0)
    home.mkdir()
    with (
        FileLock(home / ".service.lock"),
        pytest.raises(ServiceGoneError, match="Another Recitara is still trying"),
    ):
        connect()


def test_it_ends_by_itself(home: Path) -> None:
    process = subprocess.Popen([sys.executable, "-m", "recitara.service", "--idle", "1"])
    assert process.wait(60) == 0
    assert not address_file().exists()
    assert "Nobody needed" in (logs_dir() / "recitara.log").read_text()


def kill(pid: int) -> None:
    if sys.platform == "win32":
        subprocess.run(["taskkill", "/F", "/PID", str(pid)], check=True, capture_output=True)
    else:
        os.kill(pid, 9)
    time.sleep(0.3)
