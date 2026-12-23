#!/usr/bin/env python3
"""Measures whether speech engines name letters where a page means letters, and only there.

    uv run python scripts/measure_letters.py --engines kokoro piper espeak flite pico

``tests/data/pronunciation/letters.tsv`` holds sentences in which somebody goes letter by letter
or minds the Ps and Qs, sentences with words that only look like letters, and some in which people
stammer. Every sentence is said twice: as the engine takes it from the page, and with the marks
that a production adds. What counts is what the recogniser hears in the real recording. As in a
production, what went wrong is said once more, with other help.
"""

import argparse
import csv
import re
from collections import defaultdict
from dataclasses import dataclass, replace
from pathlib import Path

from recitara.domain.report import Verdict
from recitara.domain.voice import EngineVoice, VoiceDesign
from recitara.ports import Recogniser, SpeechEngine, SpeechRequest
from recitara.pronunciation.marking import Glossary
from recitara.render.recording import told_otherwise
from recitara.speechtext import to_spoken
from recitara.tts.registry import get_engine
from recitara.validation import create_recogniser
from recitara.validation.by_ear import check_words, heard_as
from recitara.validation.on_purpose import as_the_line_has_it

DATA = Path(__file__).parents[1] / "tests" / "data" / "pronunciation" / "letters.tsv"
KINDS = {"letters": "meant as letters", "words": "only look like letters", "stammer": "stammered"}
RIGHT = 0.35
"""Share of the sounds that a recogniser may get wrong. Letters are short: one vowel is a third."""


@dataclass(frozen=True)
class Target:
    """What stands between asterisks: its place in the line, and the sounds that are right."""

    start: int
    end: int
    sounds: tuple[str, ...]


@dataclass(frozen=True)
class Sentence:
    """One row of the table, as the voice gets it."""

    kind: str
    line: str
    targets: tuple[Target, ...]


def sentences() -> list[Sentence]:
    """Read the test set."""
    found = []
    with DATA.open(encoding="utf-8", newline="") as file:
        for row in csv.DictReader(file, delimiter="\t", quoting=csv.QUOTE_NONE):
            line = to_spoken(row["sentence"].replace("*", ""))
            targets, at = [], 0
            words = re.findall(r"\*([^*]+)\*", row["sentence"])
            for word, sounds in zip(words, row["sounds"].split("|"), strict=True):
                spoken = to_spoken(word).rstrip(".").lower()
                if row["kind"] == "words":
                    spoken = spoken.split()[-1]  # Of 'nineteen twenties' the end will do.
                place = re.compile(rf"(?<!\w){re.escape(spoken)}(?!\w)").search(line.lower(), at)
                assert place is not None, f"{spoken!r} is not in {line!r}"
                start, at = place.span()
                ways = (sounds,) if row["kind"] == "letters" else tuple(sounds.split())
                targets.append(Target(start, at, ways))
            found.append(Sentence(row["kind"], line, tuple(targets)))
    return found


def is_right(sentence: Sentence, transcript: str) -> bool:
    """Whether everything that matters in a sentence was heard as it should be."""
    if sentence.kind == "stammer":
        checks, _ = check_words(sentence.line, (), transcript)
        return all(check.verdict is Verdict.PASS for check in checks)
    if sentence.kind == "words":
        transcript = to_spoken(transcript)  # '1920s'
    transcript = as_the_line_has_it(sentence.line, transcript)
    for target in sentence.targets:
        heard = min(
            heard_as(sentence.line, target.start, target.end, ipa, transcript).share
            for ipa in target.sounds
        )
        if heard >= RIGHT:
            return False
    return True


def main() -> None:
    """Say everything twice, and print what was heard and how much of it was right."""
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--engines", nargs="+", default=["kokoro", "piper", "espeak", "flite"])
    given = parser.parse_args()
    listener = create_recogniser("auto")
    if listener is None:
        raise SystemExit("The recogniser is not installed: uv sync --extra asr")
    for name in given.engines:
        engine = get_engine(name)
        measure(engine, engine.cast_voice(VoiceDesign()), listener)
        engine.close()


def measure(engine: SpeechEngine, voice: EngineVoice, listener: Recogniser) -> None:
    """Print one line for every sentence that is not right in every way, and a table."""
    right: dict[tuple[str, str], int] = defaultdict(int)
    total: dict[str, int] = defaultdict(int)

    def heard(request: SpeechRequest) -> str:
        return " ".join(word.text for word in listener.transcribe(engine.synthesise(request)))

    for sentence in sentences():
        total[sentence.kind] += 1
        alone = SpeechRequest(text=sentence.line, voice=voice)
        told = replace(alone, sounds=Glossary({}).on_purpose(sentence.line))
        transcripts = {"alone": heard(alone), "told": heard(told)}
        if not is_right(sentence, transcripts["told"]):
            text, sounds = told_otherwise(told, phonemes=engine.info.capabilities.phonemes)
            transcripts["second attempt"] = heard(replace(told, text=text, sounds=sounds))
        fine = {way: is_right(sentence, text) for way, text in transcripts.items()}
        right[sentence.kind, "alone"] += fine["alone"]
        right[sentence.kind, "told"] += fine["told"]
        right[sentence.kind, "in the end"] += any((fine["told"], fine.get("second attempt")))
        if not all(fine.values()):
            print(engine.info.id, sentence.line, fine, transcripts, sep=" | ", flush=True)
    ways = ("alone", "told", "in the end")
    print(f"\n| {engine.info.name} | {' | '.join(ways)} |\n|---|---|---|---|")
    for kind, title in KINDS.items():
        cells = [f"{right[kind, way]} of {total[kind]}" for way in ways]
        print(f"| {title} | {' | '.join(cells)} |", flush=True)


if __name__ == "__main__":
    main()
