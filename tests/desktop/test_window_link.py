"""The window and a service that goes away."""

from sampled import wait_until

from recitara.desktop.bridge.link import LinkState
from recitara.ports import RecitaraError


def test_a_banner_shows_until_the_service_is_back(window) -> None:
    link = window.hub.link
    window.served.life.end("The background service was stopped.")
    wait_until(lambda: link.state is LinkState.ENDED, "the end")
    assert "was ended" in window.words()
    window.served = window._serve(0.0)
    window.click(window.item("Button", text="Start it again"))
    wait_until(lambda: link.state is LinkState.READY, "the service")
    assert "was ended" not in window.words()


def test_what_happened_meanwhile_shows_when_the_service_is_back(window) -> None:
    window.served.life.end("The background service was stopped.")
    wait_until(lambda: window.hub.link.state is LinkState.ENDED, "the end")
    window.served = window._serve(0.0)
    window.served.client.discard_project("middlemarch")
    window.recitara.bridge.startService()
    wait_until(lambda: "Middlemarch" not in window.words(), "the shelf as it is now")


def test_a_service_that_does_not_start_is_explained_and_can_be_tried_again(
    open_window, monkeypatch
) -> None:
    sample = open_window()
    sample.show("library")
    link = sample.hub.link
    works, link._connect = link._connect, _broken
    link.start()
    wait_until(lambda: "port is taken" in sample.words(), "the reason")
    link._connect = works
    sample.click(sample.item("Button", text="Try again"))
    wait_until(lambda: link.state is LinkState.READY, "the service")


def _broken():
    raise RecitaraError("The background service did not start: the port is taken.")


def test_a_mistake_of_ours_is_told_and_does_not_end_the_window(window) -> None:
    told: list[RecitaraError] = []
    window.hub.link.ask(lambda _: 1 / 0, None, told.append)
    wait_until(lambda: told, "the answer")
    assert "ZeroDivisionError" in str(told[0])


def test_work_of_one_lane_is_done_in_order(window) -> None:
    done: list[int] = []
    for number in range(20):
        window.hub.link.ask(lambda _, n=number: n, done.append, lane="one")
    wait_until(lambda: len(done) == 20, "all of it")
    assert done == list(range(20))


def test_what_comes_next_in_a_lane_finds_the_answer_before_it_taken_in(window) -> None:
    taken_in: list[int] = []
    seen: list[int] = []
    for number in range(50):
        window.hub.link.ask(
            lambda _, n=number: seen.append(len(taken_in)) or n, taken_in.append, lane="one"
        )
    wait_until(lambda: len(taken_in) == 50, "all of it")
    assert seen == list(range(50))
