"""A new key reaches the speech services, whoever asks for them at that moment."""

import threading
from collections.abc import Mapping
from pathlib import Path

from studio_fakes import ToneEngine, toolbox

from recitara.domain.engine import EngineTier
from recitara.project.config import ConfigStore
from recitara.project.store import ProjectStore
from recitara.project.studio import Studio

PATIENCE_S = 30


def test_whoever_asks_while_a_key_is_handed_over_waits_for_it(tmp_path: Path) -> None:
    engine = ToneEngine("beeps", tier=EngineTier.REMOTE)
    engine.available = False
    on_its_way, may_arrive = threading.Event(), threading.Event()

    def hand_over(_: str, keys: Mapping[str, str]) -> None:
        if keys.get("api_key"):
            on_its_way.set()
            assert may_arrive.wait(PATIENCE_S)
            engine.available = True

    studio = Studio(
        ProjectStore(tmp_path / "projects"),
        ConfigStore(tmp_path / "config.json", environ={}),
        toolbox(engine, set_speech_keys=hand_over),
    )
    assert not studio.services.engines()[0].status.available
    studio.services.update_config({}, {"beeps": "sample"}, keys_in_file=True)
    found: list[bool] = []

    def look() -> None:
        found.append(studio.services.engines()[0].status.available)

    first, second = threading.Thread(target=look), threading.Thread(target=look)
    first.start()
    assert on_its_way.wait(PATIENCE_S)
    second.start()
    second.join(0.2)  # It would be done by now if it did not wait.
    may_arrive.set()
    for thread in (first, second):
        thread.join(PATIENCE_S)
    assert found == [True, True]
