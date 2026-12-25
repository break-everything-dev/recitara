"""The worker protocol, exercised with a real process that stands in for an engine."""

import os
import sys
import threading
import time
from collections.abc import Iterator
from pathlib import Path

import pytest

from recitara.ports import CancelledByUserError
from recitara.tts.worker.host import Worker, WorkerCrashError, WorkerError

SCRIPT = """
import os, socket, sys, time

count = 0

def add(a, b):
    global count
    count += 1
    print("chatter from a library")        # must not disturb the protocol
    os.write(1, b"chatter from C code\\n")
    return {"sum": a + b, "calls": count}

def fail():
    raise ValueError("no such voice")

def die():
    print("CUDA error: device lost", file=sys.stderr, flush=True)
    os._exit(3)

def hang():
    time.sleep(60)

def go_online(host):
    socket.create_connection((host, 9), timeout=1)

def babble():
    sys.stderr.write("x" * 200_000 + "\\n")  # more than a pipe holds
    return {}
"""


@pytest.fixture
def worker(tmp_path: Path) -> Iterator[Worker]:
    script = tmp_path / "engine.py"
    script.write_text(SCRIPT, encoding="utf-8")
    worker = Worker("Toy", Path(sys.executable), script, {})
    yield worker
    worker.close()


def test_answers_and_keeps_its_state_whatever_libraries_print(worker: Worker) -> None:
    assert worker.call("add", {"a": 1, "b": 2}, timeout_s=20) == {"sum": 3, "calls": 1}
    assert worker.call("add", {"a": 2, "b": 2}, timeout_s=20) == {"sum": 4, "calls": 2}


def test_an_error_is_passed_on_and_the_process_lives(worker: Worker) -> None:
    worker.call("add", {"a": 1, "b": 1}, timeout_s=20)
    with pytest.raises(WorkerError, match="Toy could not do it: ValueError: no such voice"):
        worker.call("fail", {}, timeout_s=20)
    assert worker.call("add", {"a": 1, "b": 1}, timeout_s=20)["calls"] == 2


def test_a_crash_quotes_the_last_words_and_the_next_call_starts_afresh(worker: Worker) -> None:
    worker.call("add", {"a": 1, "b": 1}, timeout_s=20)
    with pytest.raises(WorkerCrashError, match=r"(?s)exit code 3.*CUDA error: device lost"):
        worker.call("die", {}, timeout_s=20)
    assert worker.call("add", {"a": 1, "b": 1}, timeout_s=20)["calls"] == 1


def test_a_hanging_process_is_given_up_and_replaced(worker: Worker) -> None:
    started = time.monotonic()
    with pytest.raises(WorkerError, match="did not answer"):
        worker.call("hang", {}, timeout_s=0.3)
    assert time.monotonic() - started < 10
    assert worker.call("add", {"a": 1, "b": 1}, timeout_s=20)["calls"] == 1


def test_cancelling_stops_the_process(worker: Worker) -> None:
    def cancel() -> None:
        raise CancelledByUserError("stopped")

    with pytest.raises(CancelledByUserError):
        worker.call("hang", {}, timeout_s=30, while_waiting=cancel)
    assert worker.call("add", {"a": 1, "b": 1}, timeout_s=20)["calls"] == 1


def test_closing_from_another_thread_ends_a_request_within_moments(worker: Worker) -> None:
    worker.call("add", {"a": 1, "b": 1}, timeout_s=20)
    threading.Timer(0.3, worker.close).start()
    started = time.monotonic()
    with pytest.raises(CancelledByUserError, match="Toy was stopped"):
        worker.call("hang", {}, timeout_s=60)
    assert time.monotonic() - started < 3
    assert worker.call("add", {"a": 1, "b": 1}, timeout_s=20)["calls"] == 1


def test_a_chatty_process_does_not_block(worker: Worker) -> None:
    assert worker.call("babble", {}, timeout_s=20) == {}


def test_closing_twice_is_fine(worker: Worker) -> None:
    worker.call("add", {"a": 1, "b": 1}, timeout_s=20)
    worker.close()
    worker.close()


def test_a_guest_that_only_speaks_cannot_reach_other_computers(tmp_path: Path) -> None:
    script = tmp_path / "engine.py"
    script.write_text(SCRIPT, encoding="utf-8")
    # Without its usual variables, Windows has no sockets at all.
    worker = Worker("Toy", Path(sys.executable), script, os.environ)
    try:
        for host in ("huggingface.co", "192.0.2.1"):
            with pytest.raises(
                WorkerError, match=f"no business on the internet, but wanted {host}"
            ):
                worker.call("go_online", {"host": host}, timeout_s=20)
        with pytest.raises(WorkerError, match=r"ConnectionRefusedError|TimeoutError"):
            worker.call("go_online", {"host": "127.0.0.1"}, timeout_s=20)
    finally:
        worker.close()
