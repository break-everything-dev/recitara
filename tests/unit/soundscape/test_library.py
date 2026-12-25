"""Where a sound comes from, and what happens when it cannot be had."""

import hashlib
import io
import json
import logging
from collections.abc import Iterator
from pathlib import Path

import httpx
import numpy as np
import pytest
import respx
import soundfile

from recitara.audio.loudness import event_loudness, integrated_loudness
from recitara.audio.resample import WORKING_RATE as RATE
from recitara.fetch import DownloadError
from recitara.ports import NullProgress, SoundAsset
from recitara.soundscape import REFERENCE_LUFS, SoundscapeConfig, create_library
from recitara.soundscape.catalogue import Recording, RecordingShop
from recitara.soundscape.library import MatchingLibrary
from recitara.soundscape.shelf import Shelf
from recitara.soundscape.synth import synthetic_sounds
from recitara.soundscape.user_folder import user_sounds

HOST = "https://sounds.example"


def wav(seconds: float, *, rate: int = 22_050, channels: int = 1, seed: int = 0) -> bytes:
    noise = np.random.default_rng(seed).normal(0, 0.05, (round(seconds * rate), channels))
    file = io.BytesIO()
    soundfile.write(file, noise, rate, format="WAV")
    return file.getvalue()


def recording(content: bytes, **changes: object) -> Recording:
    facts: dict[str, object] = {
        "id": "gate",
        "title": "Garden gate",
        "kind": "event",
        "tags": ("creaking gate",),
        "source": f"{HOST}/gate",
        "url": f"{HOST}/gate.wav",
        "sha256": hashlib.sha256(content).hexdigest(),
        "bytes": len(content),
        "licence": "CC0-1.0",
        "author": "A. Smith",
    }
    return Recording.model_validate(facts | changes)


def library(folder: Path, *recordings: Recording, allow_download: bool = True) -> MatchingLibrary:
    shelf = Shelf(folder / "prepared")
    shop = RecordingShop(folder / "recordings", shelf, allow_download=allow_download)
    return MatchingLibrary([*shop.sounds(recordings), *synthetic_sounds(shelf)], shelf)


@pytest.fixture
def host() -> Iterator[respx.MockRouter]:
    with respx.mock(base_url=HOST, assert_all_called=False) as router:
        yield router


def found(asset: SoundAsset | None) -> SoundAsset:
    assert asset is not None
    return asset


# --- Recordings ----------------------------------------------------------------------


def test_a_recording_is_fetched_once_and_carries_its_paperwork(
    tmp_path: Path, host: respx.MockRouter
) -> None:
    content = wav(2)
    route = host.get("/gate.wav").respond(content=content)
    first = found(library(tmp_path, recording(content)).find("a creaking gate", loop=False))
    again = library(tmp_path, recording(content), allow_download=False)
    second = found(again.find("the gate creaked", loop=False))

    assert route.call_count == 1
    np.testing.assert_allclose(first.clip.samples, second.clip.samples, atol=1e-6)
    assert (first.id, first.title, first.author) == ("gate", "Garden gate", "A. Smith")
    assert (first.licence, first.source_url) == ("CC0-1.0", f"{HOST}/gate")
    assert not first.loopable
    assert not first.synthetic
    assert first.clip.sample_rate == RATE
    assert first.clip.samples.shape == (2 * RATE, 2)
    assert event_loudness(first.clip.samples, RATE) == pytest.approx(REFERENCE_LUFS, abs=0.3)


def test_only_the_useful_part_of_a_recording_is_used(
    tmp_path: Path, host: respx.MockRouter
) -> None:
    content = wav(9)
    host.get("/gate.wav").respond(content=content)
    entry = recording(content, start_s=2, end_s=3.5)
    asset = found(library(tmp_path, entry).find("creaking gate", loop=False))
    assert asset.clip.duration_s == pytest.approx(1.5, abs=0.001)


@respx.mock
def test_all_sounds_are_fetched_except_from_a_server_that_is_out(tmp_path: Path) -> None:
    content = wav(1)
    busy = "https://busy.example"
    refused = respx.get(url__startswith=busy).respond(429, headers={"Retry-After": "3600"})
    respx.get(f"{HOST}/gone.wav").respond(404)
    respx.get(f"{HOST}/gate.wav").respond(content=content)
    wanted = [
        recording(content, id="one", url=f"{busy}/one.wav"),
        recording(content, id="two", url=f"{busy}/two.wav"),
        recording(content, id="gone", title="Lost bell", url=f"{HOST}/gone.wav"),
        recording(content),
    ]
    shop = RecordingShop(tmp_path / "recordings", Shelf(tmp_path / "prepared"), allow_download=True)
    with pytest.raises(DownloadError) as failure:
        shop.fetch(wanted, NullProgress())
    assert refused.call_count == 1
    assert str(failure.value) == (
        "3 of 4 sounds are still missing. Could not download the sound “Garden gate” from "
        "busy.example: the server has too much to do and asks for a pause of 1 h 00 min. Try again "
        "after that. What has arrived is kept. Could not download the sound “Lost bell” from "
        "sounds.example: the server answered 404 Not Found."
    )
    with pytest.raises(DownloadError, match="3 of 4 sounds are still missing"):
        shop.fetch(wanted, NullProgress())


@pytest.mark.parametrize(
    "failure",
    [
        pytest.param({"status_code": 404}, id="gone"),
        pytest.param({"status_code": 429}, id="host is busy"),
        pytest.param({"content": b"not what was promised"}, id="damaged"),
    ],
)
def test_synthesis_steps_in_when_a_download_fails(
    tmp_path: Path,
    host: respx.MockRouter,
    failure: dict[str, object],
    caplog: pytest.LogCaptureFixture,
) -> None:
    host.get("/gate.wav").respond(**failure)  # type: ignore[arg-type]
    door = recording(b"the real thing", tags=("creaking door",))
    with caplog.at_level(logging.INFO, logger="recitara.soundscape"):
        asset = found(library(tmp_path, door).find("a creaking door", loop=False))
    assert asset.id == "synthetic:door-creak"
    assert asset.synthetic
    assert "creaking door" in caplog.text
    assert not [record for record in caplog.records if record.levelno > logging.INFO]


def test_without_internet_we_do_not_wait_for_every_sound(
    tmp_path: Path, host: respx.MockRouter
) -> None:
    route = host.get(url__startswith=HOST).mock(side_effect=httpx.ConnectTimeout("no route"))
    sounds = library(
        tmp_path,
        recording(b"1", tags=("creaking door",)),
        recording(b"2", id="chains", tags=("rattling chains",), url=f"{HOST}/chains.wav"),
    )
    assert found(sounds.find("a creaking door", loop=False)).synthetic
    assert found(sounds.find("rattling chains", loop=False)).synthetic
    assert route.call_count == 1


def test_nothing_is_downloaded_unless_allowed(tmp_path: Path, host: respx.MockRouter) -> None:
    route = host.get("/gate.wav").respond(content=b"")
    sounds = library(tmp_path, recording(b"1", tags=("creaking door",)), allow_download=False)
    assert found(sounds.find("a creaking door", loop=False)).synthetic
    assert not route.called


def test_no_answer_when_the_only_recording_cannot_be_had(tmp_path: Path) -> None:
    owl = recording(b"1", tags=("hooting owl",))
    assert library(tmp_path, owl, allow_download=False).find("an owl hoots", loop=False) is None


# --- Beds and events -----------------------------------------------------------------


def test_an_event_can_recur_in_a_bed_if_its_entry_says_so(
    tmp_path: Path, host: respx.MockRouter
) -> None:
    content = wav(1)
    host.get("/gate.wav").respond(content=content)
    once = library(tmp_path / "a", recording(content))
    now_and_then = library(tmp_path / "b", recording(content, repeats_every_s=12))
    assert found(once.find("creaking gate", loop=False)).loopable is False
    bed = found(now_and_then.find("creaking gate", loop=True))
    assert bed.loopable
    assert bed.id == "gate"
    assert bed.clip.duration_s == pytest.approx(60)


def test_a_mentioned_wind_is_a_gust_not_a_loop(tmp_path: Path) -> None:
    gust = found(library(tmp_path).find("a gust of wind", loop=False))
    assert not gust.loopable
    assert 5 < gust.clip.duration_s < 10
    assert np.abs(gust.clip.samples[-1]).max() < 0.001


def test_two_layers_share_one_credit_line(tmp_path: Path, host: respx.MockRouter) -> None:
    content = wav(14)
    host.get("/gate.wav").respond(content=content)
    crickets = recording(content, id="owls", title="Owls", kind="bed", tags=("hooting owls",))
    asset = found(library(tmp_path, crickets).find("owls hooting, distant thunder", loop=True))
    assert asset.id == "owls+synthetic:distant-thunder"
    assert asset.title == "Owls and Distant thunder"
    assert asset.author == "A. Smith; Recitara (generated)"
    assert asset.licence == "CC0-1.0"
    assert not asset.synthetic
    assert asset.loopable
    assert integrated_loudness(asset.clip.samples, RATE) == pytest.approx(REFERENCE_LUFS, abs=0.5)


def test_the_seed_decides_and_is_repeatable(tmp_path: Path) -> None:
    sounds = library(tmp_path)
    one, same, other = (
        found(sounds.find("rattling chains", loop=False, seed=seed)).clip.samples
        for seed in (1, 1, 2)
    )
    np.testing.assert_array_equal(one, same)
    assert len(one) != len(other) or not np.allclose(one, other)


# --- The user's own folder -----------------------------------------------------------


def own_library(folder: Path) -> MatchingLibrary:
    shelf = Shelf(folder.parent / "prepared")
    return MatchingLibrary([*user_sounds(folder, shelf), *synthetic_sounds(shelf)], shelf)


def test_the_users_own_sound_comes_first(tmp_path: Path) -> None:
    folder = tmp_path / "mine"
    (folder / "bells").mkdir(parents=True)
    (folder / "bells" / "Old_church-bell 03.wav").write_bytes(wav(3))
    asset = found(own_library(folder).find("the church bell tolls", loop=False))
    assert asset.id == "user:bells/Old_church-bell 03.wav"
    assert asset.licence == "Supplied by the user"
    assert not asset.synthetic


def test_a_sidecar_file_says_what_the_name_does_not(tmp_path: Path) -> None:
    (tmp_path / "mine").mkdir()
    (tmp_path / "mine" / "ZOOM0042.wav").write_bytes(wav(5))
    (tmp_path / "mine" / "ZOOM0042.json").write_text(
        json.dumps(
            {
                "title": "Lake at my cottage",
                "tags": ["water lapping", "lake"],
                "licence": "CC BY 4.0",
                "author": "B. Jones",
                "loop": True,
                "camera": "not our business",
            }
        )
    )
    asset = found(own_library(tmp_path / "mine").find("the lake at night", loop=True))
    assert asset.title == "Lake at my cottage"
    assert (asset.licence, asset.author) == ("CC BY 4.0", "B. Jones")
    assert asset.loopable


def test_words_the_library_has_never_heard_of_still_find_the_users_file(tmp_path: Path) -> None:
    (tmp_path / "mine").mkdir()
    (tmp_path / "mine" / "bagpipes.wav").write_bytes(wav(4, channels=2))
    asset = found(own_library(tmp_path / "mine").find("a bagpipe playing", loop=False))
    assert asset.id == "user:bagpipes.wav"


def test_unusable_files_are_reported_and_skipped(
    tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    (tmp_path / "mine").mkdir()
    (tmp_path / "mine" / "chains.wav").write_bytes(b"RIFF, but not really")
    (tmp_path / "mine" / "thunder.wav").write_bytes(wav(2))
    (tmp_path / "mine" / "thunder.json").write_text('{"tags": "should be a list"}')
    sounds = own_library(tmp_path / "mine")
    assert found(sounds.find("rattling chains", loop=False)).synthetic
    assert found(sounds.find("thunder", loop=False)).id == "user:thunder.wav"
    assert "chains.wav" in caplog.text
    assert "thunder.json" in caplog.text


# --- All together --------------------------------------------------------------------


def test_the_real_library_works_offline(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, host: respx.MockRouter
) -> None:
    monkeypatch.setenv("RECITARA_HOME", str(tmp_path))
    sounds = create_library(SoundscapeConfig(allow_download=False))
    bed = found(sounds.find("wind in the old house, a clock ticking", loop=True, seed=3))
    assert bed.synthetic
    assert bed.loopable
    assert bed.id.count("synthetic:") == 2
    assert sounds.find("voices whispering in Latin", loop=True) is None
    assert not host.calls
