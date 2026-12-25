"""Turns measurements and corpus metadata into the voice tables in ``recitara/tts/data``.

Development tool, not part of Recitara. Needs, in one folder:

    kokoro.jsonl, piper.jsonl, pocket.jsonl   from ``scripts/measure_voices.py``
    speaker-info.txt                          VCTK: age, gender and accent of each speaker
    SPEAKERS.TXT                              LibriSpeech: gender of each speaker

    python scripts/build_voice_tables.py measurements/

Where facts come from: pitch, pace and timbre are measured. Gender is the corpus's or the
publisher's. Quality combines grades and listening models for Kokoro, and intelligibility,
noise and liveliness elsewhere. Ages are known for VCTK only. The others are guesses and
tagged as such: for Kokoro and Pocket ours, for LibriTTS from the measurements. (A model that
estimates age from recordings took VCTK's 23-year-olds for 36, so we use none.)
"""

import json
import sys
from collections.abc import Callable
from pathlib import Path
from typing import Any

import numpy as np

TABLES = Path(__file__).parents[1] / "src/recitara/tts/data"
READING_WPM = 185
"""Ordinary pace of our passage, which has only one pause; 155 words a minute in a book."""
BANDS = 10
PER_BAND = 7
"""LibriTTS speakers to keep for each gender and tenth of the pitch range."""

# Quality, our estimate of the perceived age, and timbre that measurements do not show. Quality is
# half the publisher's grade and half what two listening models (UTMOS, NISQA) gave the voice.
KOKORO: dict[str, tuple[float, int, tuple[str, ...]]] = {
    "af_heart": (0.9, 28, ("warm",)),
    "af_bella": (0.65, 30, ("warm",)),
    "af_nicole": (0.5, 28, ("breathy", "soft")),
    "af_aoede": (0.65, 26, ()),
    "af_kore": (0.75, 34, ()),
    "af_sarah": (0.75, 27, ()),
    "af_alloy": (0.6, 36, ()),
    "af_nova": (0.65, 33, ()),
    "af_sky": (0.6, 22, ()),
    "af_jessica": (0.6, 20, ()),
    "af_river": (0.55, 30, ()),
    "am_fenrir": (0.65, 32, ()),
    "am_michael": (0.65, 40, ("warm",)),
    "am_puck": (0.75, 27, ()),
    "am_echo": (0.55, 33, ()),
    "am_eric": (0.5, 30, ()),
    "am_liam": (0.55, 24, ()),
    "am_onyx": (0.5, 45, ("booming",)),
    "am_santa": (0.35, 66, ("gravelly",)),
    "am_adam": (0.45, 36, ()),
    "bf_emma": (0.7, 40, ("warm",)),
    "bf_isabella": (0.65, 35, ()),
    "bf_alice": (0.55, 26, ()),
    "bf_lily": (0.5, 22, ()),
    "bm_george": (0.6, 48, ("warm",)),
    "bm_fable": (0.65, 34, ()),
    "bm_lewis": (0.4, 50, ("gravelly",)),
    "bm_daniel": (0.45, 42, ()),
}
# Name of the VCTK speaker behind each preset, or what we hear: gender, age, accent. Not here:
# cosette and jean, whose recordings may not be used commercially.
POCKET: dict[str, str | tuple[str, int, str]] = {
    "alba": ("male", 28, ""),  # named after the actress, but pitch and formants are a man's
    "anna": "p228",
    "azelma": "p303",
    "bill_boerst": ("male", 60, "en-US"),
    "caro_davy": ("female", 42, "en-GB"),
    "charles": "p254",
    "eponine": "p262",
    "eve": "p361",
    "fantine": "p244",
    "george": "p315",
    "jane": "p339",
    "javert": ("male", 45, "en-US"),
    "marius": ("male", 28, "en-US"),
    "mary": "p333",
    "michael": "p360",
    "paul": "p259",
    "peter_yearsley": ("male", 66, "en-GB"),
    "stuart_bell": ("male", 50, "en-GB"),
    "vera": "p229",
}
VCTK_ACCENTS = {
    "English": "en-GB", "British": "en-GB", "Scottish": "en-GB (Scottish)",
    "Welsh": "en-GB (Welsh)", "NorthernIrish": "en-GB (Northern Irish)", "Irish": "en-IE",
    "American": "en-US", "Canadian": "en-CA", "Australian": "en-AU", "NewZealand": "en-NZ",
    "SouthAfrican": "en-ZA", "Indian": "en-IN",
}  # fmt: skip

Voice = dict[str, Any]
GUESSED = ["age guessed"]


def rank(values: list[float]) -> Callable[[float], float]:
    """Return a function that says what share of ``values`` lies below a value."""
    ordered = np.sort(values)
    return lambda value: float(np.searchsorted(ordered, value) / len(ordered))


def add_timbre(voices: list[Voice]) -> None:
    """Name what stands out about each voice compared with others of the same gender."""
    for gender in ("female", "male"):
        group = [voice for voice in voices if voice["gender"] == gender]
        bright = rank([voice["raw"]["brightness_db"] for voice in group])
        clear = rank([voice["raw"]["clarity_db"] for voice in group])
        for voice in group:
            raw, found = voice["raw"], list(voice["timbre"])
            # In a whispery voice the high frequencies are breath, not brilliance.
            if bright(raw["brightness_db"]) > 0.75 and "breathy" not in found:
                found.append("bright")
            if bright(raw["brightness_db"]) < 0.25 and "warm" not in found:
                found.append("dark")
            if clear(raw["clarity_db"]) > 0.75:
                found.append("smooth")
            if clear(raw["clarity_db"]) < 0.2:
                found.append("gravelly" if gender == "male" else "breathy")
            voice["timbre"] = list(dict.fromkeys(found))


def measured(raw: dict[str, Any], **facts: Any) -> Voice:
    """Combine a measurement with what is known about the speaker."""
    pace = min(1.35, max(0.85, raw["words_per_minute"] / READING_WPM))
    return {**facts, "pitch_hz": raw["pitch_hz"], "pace": round(pace, 2), "raw": raw}


def heard_quality(raw: dict[str, Any], best: float) -> float:
    """Judge by ear what nobody has graded: clear, quiet and lively is good."""
    unclear = 1.5 * max(0.0, raw["word_errors"] - 0.05)
    noisy = 0.02 * max(0.0, raw["floor_db"] + 40)
    lively = 0.015 * min(8.0, raw["liveliness_st"])
    return round(max(0.05, min(best, best - 0.1 + lively - unclear - noisy)), 2)


def kokoro(rows: list[dict[str, Any]]) -> list[Voice]:
    """All English voices."""
    voices = []
    for raw in rows:
        quality, age, timbre = KOKORO[raw["id"]]
        accent, gender = raw["id"][:2]
        facts = {
            "id": raw["id"],
            "name": raw["id"][3:].title(),
            "gender": "female" if gender == "f" else "male",
            "age": age,
            "accent": "en-GB" if accent == "b" else "en-US",
            "timbre": list(timbre),
            "quality": quality,
            "tags": GUESSED,
        }
        voices.append(measured(raw, **facts))
    return voices


def vctk_people(table: Path) -> dict[str, dict[str, Any]]:
    """Gender, age and accent of every VCTK speaker, from the corpus's own table."""
    people = {}
    for line in table.read_text(encoding="utf-8").splitlines()[1:]:
        speaker, age, gender, accent = line.split()[:4]
        people["p" + speaker.removeprefix("p")] = {
            "gender": "female" if gender == "F" else "male",
            "age": int(age),
            "accent": VCTK_ACCENTS.get(accent, ""),
        }
    return people


def vctk(rows: list[dict[str, Any]], people: dict[str, dict[str, Any]]) -> list[Voice]:
    """Every speaker that passes the checks."""
    voices = []
    for raw in rows:
        speaker = raw["id"].split("/")[1]
        if speaker in people and acceptable(raw):
            facts = {"id": raw["id"], "name": f"VCTK {speaker}", **people[speaker], "timbre": []}
            voices.append(measured(raw, **facts, quality=heard_quality(raw, 0.6)))
    return voices


def readers(rows: list[dict[str, Any]]) -> list[Voice]:
    """The American men who have a model each. How old they sound is our guess."""
    ages = {"norman": 60, "john": 45, "mike": 32}
    voices = []
    for raw in rows:
        name = raw["id"].split("/")[1]
        facts = {"id": raw["id"], "name": name.title(), "gender": "male", "age": ages[name]}
        facts |= {"accent": "en-US", "timbre": [], "tags": GUESSED}
        voices.append(measured(raw, **facts, quality=heard_quality(raw, 0.6)))
    return voices


def pocket(rows: list[dict[str, Any]], people: dict[str, dict[str, Any]]) -> list[Voice]:
    """The presets, most of whom are VCTK speakers too."""
    voices = []
    for raw in rows:
        origin = POCKET[raw["id"]]
        if isinstance(origin, str):
            person = people[origin]
        else:
            person = dict(zip(("gender", "age", "accent"), origin, strict=True))
            person["tags"] = GUESSED
        name = raw["id"].replace("_", " ").title()
        facts = {"id": raw["id"], "name": name, **person, "timbre": []}
        voices.append(measured(raw, **facts, quality=heard_quality(raw, 0.75)))
    return voices


def libritts(rows: list[dict[str, Any]], table: Path) -> list[Voice]:
    """The best speakers of each gender, spread over the whole range of pitch."""
    genders = {}
    for line in table.read_text(encoding="utf-8").splitlines():
        if not line.startswith(";"):
            speaker, gender = (field.strip() for field in line.split("|")[:2])
            genders[speaker] = "female" if gender == "F" else "male"
    voices = []
    for raw in rows:
        speaker = raw["id"].split("/")[1]
        gender = genders[speaker]
        likely = raw["pitch_hz"] > 130 if gender == "female" else raw["pitch_hz"] < 185
        if likely and acceptable(raw):
            facts = {"id": raw["id"], "name": f"LibriTTS {speaker}", "gender": gender}
            facts |= {"accent": "en-US", "timbre": [], "tags": GUESSED}
            voices.append(measured(raw, **facts, quality=heard_quality(raw, 0.6)))
    guess_ages(voices)
    return spread(voices)


def guess_ages(voices: list[Voice]) -> None:
    """Rank the speakers of each gender by what age does to a voice, between 22 and 70.

    Voices get rougher and slower with age, and women's get lower.
    """
    for gender in ("female", "male"):
        group = [voice for voice in voices if voice["gender"] == gender]
        clear = rank([voice["raw"]["clarity_db"] for voice in group])
        quick = rank([voice["raw"]["words_per_minute"] for voice in group])
        high = rank([voice["raw"]["pitch_hz"] for voice in group])
        youth = []
        for voice in group:
            raw = voice["raw"]
            signs = [clear(raw["clarity_db"]), quick(raw["words_per_minute"])]
            if gender == "female":
                signs.append(high(raw["pitch_hz"]))
            youth.append(sum(signs) / len(signs))
        place = rank(youth)
        for voice, young in zip(group, youth, strict=True):
            voice["age"] = round(70 - 48 * place(young))


def spread(voices: list[Voice]) -> list[Voice]:
    """Take turns between bands of pitch, best voice of each band first."""
    kept: list[Voice] = []
    for gender in ("female", "male"):
        group = sorted(
            (voice for voice in voices if voice["gender"] == gender), key=lambda v: v["pitch_hz"]
        )
        bands = [list(band) for band in np.array_split(np.array(group, dtype=object), BANDS)]
        for band in bands:
            band.sort(key=lambda voice: -voice["quality"])
            kept += band[:PER_BAND]
    return kept


def acceptable(raw: dict[str, Any]) -> bool:
    """Reject the unintelligible and the noisy."""
    return bool(raw["word_errors"] <= 0.2 and raw["floor_db"] < -30 and raw["clarity_db"] > 4)


def write(name: str, voices: list[Voice]) -> None:
    """Store a table, best voice first, one voice per line."""
    add_timbre(voices)
    lines = [
        json.dumps({key: value for key, value in voice.items() if key != "raw"})
        for voice in sorted(voices, key=lambda voice: -voice["quality"])
    ]
    text = '{"voices": [\n' + ",\n".join(lines) + "\n]}\n"
    (TABLES / f"{name}.json").write_text(text, encoding="utf-8")
    print(name, len(lines), "voices")


def main() -> None:
    """Rebuild every table whose measurements are present."""
    folder = Path(sys.argv[1])

    def rows(name: str) -> list[dict[str, Any]]:
        path = folder / f"{name}.jsonl"
        lines = path.read_text(encoding="utf-8").splitlines() if path.exists() else []
        return list({row["id"]: row for row in map(json.loads, lines)}.values())

    people = vctk_people(folder / "speaker-info.txt")
    if found := rows("pocket"):
        write("pocket", pocket(found, people))
    if found := rows("kokoro"):
        write("kokoro", kokoro(found))
    if found := rows("piper"):
        british = [row for row in found if "vctk" in row["id"]]
        american = [row for row in found if "libritts" in row["id"]]
        single = [row for row in found if row["id"].split("/")[1].isalpha()]
        voices = vctk(british, people) + readers(single)
        if american:
            voices += libritts(american, folder / "SPEAKERS.TXT")
        write("piper", voices)


if __name__ == "__main__":
    main()
