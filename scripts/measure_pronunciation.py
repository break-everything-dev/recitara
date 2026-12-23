#!/usr/bin/env python3
"""Measures how well the speech engines say the words of the test set.

    uv run python scripts/measure_pronunciation.py --engines kokoro piper espeak flite pico

``tests/data/pronunciation`` holds 191 words with reference pronunciations and 32 sentences with
words that have two readings. Every word is said three times by every engine: as the engine takes
it from the page, with the sounds that Recitara works out by rule, and with those that a language
model gave (``with-model.json``). Two things are measured.

* What was meant: the phonemes the engine would speak, where it tells them.
* What was heard: the real recording, turned back into words by the recogniser and from there
  into sounds. This flatters nobody: a recogniser that does not know a name writes something near.

A word counts as right if nobody would call it mispronounced (``pronunciation.likeness``).
Results are kept in ``--out`` line by line, so that a long run can be continued.
"""

import argparse
import csv
import json
import re
import subprocess
from collections import defaultdict
from collections.abc import Callable, Iterable, Mapping
from dataclasses import dataclass, field
from pathlib import Path

from recitara.domain.evidence import Basis
from recitara.domain.pronunciation import WordList
from recitara.domain.voice import EngineVoice, VoiceDesign
from recitara.ports import SaidAs, SpeechEngine, SpeechRequest
from recitara.pronunciation.initials import spelt_out
from recitara.pronunciation.likeness import RIGHT, distance, error_rate, without_stress
from recitara.pronunciation.marking import Glossary
from recitara.pronunciation.sounds import Phones, UnreadableSoundsError, parse, to_ipa
from recitara.pronunciation.suggesting import plain_letters
from recitara.speechtext import to_spoken
from recitara.tts.registry import get_engine
from recitara.validation import create_recogniser
from recitara.validation.by_ear import heard_as

DATA = Path(__file__).parents[1] / "tests" / "data" / "pronunciation"
WAYS = ("alone", "rules", "model")
NO_STRESS = ("wiktionary", "made with the word")
"""References that do not say where the stress is."""
PUBLISHED = "published"
OWN_VIEW = ("judgement", "made with the word", "none", "letters")


@dataclass(frozen=True)
class Word:
    """One line of ``words.tsv``."""

    group: str
    word: str
    sentence: str
    references: tuple[Phones, ...]
    source: str

    @property
    def is_published(self) -> bool:
        """Whether somebody else wrote down how it is said."""
        return self.source.split(":")[0] not in OWN_VIEW

    @property
    def is_letters(self) -> bool:
        """Whether it is right to name the letters."""
        return self.source == "letters" or (self.word.isupper() and self.group == "letters")


@dataclass
class Score:
    """What one engine made of one group in one way."""

    words: int = 0
    spelt: int = 0
    right: int = 0
    errors: float = 0.0
    lines: list[str] = field(default_factory=list)


def words() -> list[Word]:
    """Read the test set."""
    with (DATA / "words.tsv").open(encoding="utf-8", newline="") as file:
        return [
            Word(
                row["group"],
                row["word"],
                row["sentence"],
                tuple(parse(sound) for sound in row["sounds"].split()),
                row["source"],
            )
            for row in csv.DictReader(file, delimiter="\t", quoting=csv.QUOTE_NONE)
        ]


def glossary(name: str) -> Glossary:
    """Return what a production would tell the voices, from a stored word list."""
    listed = WordList.model_validate_json((DATA / f"{name}.json").read_bytes())
    return Glossary(
        {
            word.written: word.said.value
            for word in listed.words
            if word.said.basis is not Basis.DEFAULT and word.said.value
        }
    )


# --- What an engine means to say ----------------------------------------------------------


def phonemes_of(engine: str) -> Callable[[str, tuple[SaidAs, ...]], str] | None:
    """Return a function that tells which phonemes an engine makes of a text, if it can say."""
    if engine == "espeak":
        return lambda text, _: _printed(["espeak-ng", "-v", "en", "-q", "--ipa", text])
    if engine == "flite":
        return lambda text, _: _from_arpabet(_printed(["flite", "-t", text, "-ps", "-o", "none"]))
    if engine in ("kokoro", "piper"):
        from kokoro_onnx.tokenizer import Tokenizer

        tokenizer = Tokenizer()
        return lambda text, _: str(tokenizer.phonemize(text, "en-gb"))
    return None


def _printed(command: list[str]) -> str:
    return subprocess.run(command, capture_output=True, text=True, check=True).stdout.strip()


def _from_arpabet(names: str) -> str:
    table = {
        "iy": "iː", "ih": "ɪ", "eh": "ɛ", "ae": "æ", "aa": "ɑː", "ao": "ɔː", "ah": "ʌ", "uh": "ʊ",
        "uw": "uː", "er": "ɜːr", "ax": "ə", "ey": "eɪ", "ay": "aɪ", "oy": "ɔɪ", "aw": "aʊ",
        "ow": "oʊ", "ng": "ŋ", "th": "θ", "dh": "ð", "sh": "ʃ", "zh": "ʒ", "ch": "tʃ", "jh": "dʒ",
        "g": "ɡ", "hh": "h", "y": "j", "pau": "",
    }  # fmt: skip
    return "".join(table.get(name, name) for name in names.split())


def said_alone(word: str, tell: Callable[[str, tuple[SaidAs, ...]], str]) -> Phones:
    """Return the sounds an engine gives a word that it has to find out by itself."""
    raw = re.sub(r"\([^)]*\)", "", tell(to_spoken(word), ())).replace("_", "")
    try:
        return parse(re.sub(r"[^\w\sˈˌː\u0303-]", "", raw))
    except UnreadableSoundsError:
        return ()


def is_spelt(word: Word, said: Phones) -> bool:
    """Whether letters are named at the beginning or the end of a word that has none to name."""
    if word.is_letters or not said:
        return False
    letters = plain_letters(word.word)
    vowels = "aeiouy"
    ipa = to_ipa(said).replace("ˈ", "").replace("ˌ", "").replace(" ", "")

    def name(letter: str) -> str:
        return to_ipa(spelt_out(letter)).replace("ˈ", "")

    begins = len(letters) > 1 and letters[1] not in vowels and letters[0] not in vowels
    first = begins and ipa.startswith(name(letters[0]))
    last_alone = word.word[-1:].isupper() and len(word.word) > 2
    return first or (last_alone and ipa.endswith(name(letters[-1])))


# --- Measuring ----------------------------------------------------------------------------


def closest(said: Phones, word: Word) -> tuple[bool, float]:
    """Compare with the nearest reference: is it right, and which share of the sounds is not."""
    if word.source in NO_STRESS:
        plain = without_stress(said)
        distances = [
            distance(plain, without_stress(meant), mind_stress=False) for meant in word.references
        ]
    else:
        distances = [distance(said, meant) for meant in word.references]
    return min(distances) < RIGHT, min(1.0, min(error_rate(said, m) for m in word.references))


def meant(engine: str, chosen: Iterable[Word], told: Mapping[str, Glossary]) -> dict:
    """Score the phonemes of one engine, by way and group."""
    tell = phonemes_of(engine)
    scores: dict[tuple[str, str], Score] = defaultdict(Score)
    if tell is None:
        return scores
    for word in chosen:
        for way in WAYS:
            marks = told[way].in_text(word.word) if way in told else ()
            said = parse(marks[0].ipa) if marks else said_alone(word.word, tell)
            right, errors = closest(said, word) if said and word.references else (False, 1.0)
            for group in (word.group, "all", *([PUBLISHED] if word.is_published else [])):
                score = scores[way, group]
                score.words += 1
                score.spelt += is_spelt(word, said)
                if word.references:
                    score.right += right
                    score.errors += errors
                    line = f"{word.word}\t{to_ipa(said) if said else '-'}\t{right}"
                    score.lines.append(line + ("\tSPELT" if is_spelt(word, said) else ""))
                elif is_spelt(word, said):
                    score.lines.append(f"{word.word}\t{to_ipa(said)}\tSPELT")
    return scores


def heard(
    engine: SpeechEngine,
    voice: EngineVoice,
    chosen: Iterable[Word],
    told: Mapping[str, Glossary],
    out: Path,
) -> list[dict]:
    """Record every word in its sentence and note what the recogniser hears."""
    listener = create_recogniser("auto")
    if listener is None:
        raise SystemExit("The recogniser is not installed: uv sync --extra asr")
    path = out / f"heard-{engine.info.id}.jsonl"
    done = [json.loads(line) for line in path.read_text().splitlines()] if path.exists() else []
    known = {(row["word"], row["way"]) for row in done}
    with path.open("a", encoding="utf-8") as file:
        for word in chosen:
            text = to_spoken(word.sentence)
            for way in WAYS:
                if (word.word, way) in known:
                    continue
                marks = told[way].in_text(text) if way in told else ()
                same = next(
                    (r for r in done if r["word"] == word.word and r["told"] == _ipa(marks)), 0
                )
                if same:  # Told the same, it says the same.
                    done.append({**same, "way": way})
                    file.write(json.dumps(done[-1], ensure_ascii=False) + "\n")
                    continue
                clip = engine.synthesise(SpeechRequest(text=text, voice=voice, sounds=marks))
                transcript = " ".join(w.text for w in listener.transcribe(clip))
                spoken = to_spoken(word.word).strip(".")
                start = text.lower().index(spoken.lower())
                best = [
                    heard_as(text, start, start + len(spoken), to_ipa(meant), transcript)
                    for meant in word.references or (marks and [parse(marks[0].ipa)]) or ()
                ]
                nearest = min(best, key=lambda one: one.share, default=None)
                row = {
                    "word": word.word,
                    "group": word.group,
                    "way": way,
                    "heard": nearest.text if nearest else transcript,
                    "share": round(nearest.share, 3) if nearest else None,
                    "spelt": bool(nearest and nearest.spelt_out and not word.is_letters),
                    "told": _ipa(marks),
                }
                done.append(row)
                file.write(json.dumps(row, ensure_ascii=False) + "\n")
                file.flush()
    return done


def _ipa(marks: tuple[SaidAs, ...]) -> str:
    return marks[0].ipa if marks else ""


def readings(engine: str) -> list[tuple[str, ...]]:
    """Count for how many of the words with two readings the right one is chosen."""
    tell = phonemes_of(engine)
    with (DATA / "readings.tsv").open(encoding="utf-8", newline="") as file:
        rows = list(csv.DictReader(file, delimiter="\t", quoting=csv.QUOTE_NONE))
    listed = {
        way: {
            one.span.start: one.said.value
            for one in WordList.model_validate_json((DATA / f"{name}.json").read_bytes()).readings
            if one.span.chapter == 1
        }
        for way, name in (("rules", "by-rule"), ("model", "with-model"))
    }
    right: dict[str, int] = dict.fromkeys(WAYS, 0)
    at = len("CHAPTER II\n\n")
    for row in rows:
        before, word, after = row["sentence"].split("*")
        place, at = at + len(before), at + len(before + word + after) + 2
        meant, other = parse(row["sounds"]), parse(row["other"])
        spoken = [] if tell is None else tell(before + word + after, ()).split()
        near = spoken[max(0, len(before.split()) - 1) : len(before.split()) + 2]
        sounds = [one for one in map(_readable, near) if one]
        alone = min((distance(one, meant) for one in sounds), default=9) < min(
            (distance(one, other) for one in sounds), default=0
        )
        right["alone"] += alone
        for way in ("rules", "model"):
            chosen = listed[way].get(place)
            right[way] += alone if chosen is None else chosen == row["sounds"]
    return [
        ("words with two readings", *WAYS),
        (engine, *(f"{right[w]} of {len(rows)}" for w in WAYS)),
    ]


def _readable(ipa: str) -> Phones:
    try:
        return parse(re.sub(r"[^\w\sˈˌː]", "", ipa))
    except UnreadableSoundsError:
        return ()


def table(title: str, rows: Iterable[tuple[str, ...]]) -> None:
    """Print a Markdown table."""
    header, *body = rows
    print(f"\n{title}\n\n| {' | '.join(header)} |\n|{'---|' * len(header)}")
    for row in body:
        print(f"| {' | '.join(row)} |")


def main() -> None:
    """Measure what was asked for and print the tables."""
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--engines", nargs="+", default=["kokoro", "piper", "espeak", "flite"])
    parser.add_argument("--listen", action="store_true", help="record and recognise, too; slow")
    parser.add_argument("--every", type=int, default=1, help="take only every nth word")
    parser.add_argument("--out", type=Path, default=Path("pronunciation-results"))
    parser.add_argument("--details", action="store_true", help="print every word")
    given = parser.parse_args()
    given.out.mkdir(parents=True, exist_ok=True)
    chosen = words()[:: given.every]
    told = {"rules": glossary("by-rule"), "model": glossary("with-model")}
    for name in given.engines:
        scores = meant(name, chosen, told)
        if scores:
            groups = [*dict.fromkeys(word.group for word in chosen), "all", PUBLISHED]
            rows = [
                (
                    "group",
                    *(
                        f"{way}: {what}"
                        for way in WAYS
                        for what in ("spelt out", "right", "errors")
                    ),
                )
            ]
            for group in groups:
                cells = []
                for way in WAYS:
                    score = scores[way, group]
                    rated = max(1, len(score.lines))
                    cells += [
                        f"{score.spelt} of {score.words}",
                        f"{score.right / rated:.0%}",
                        f"{score.errors / rated:.0%}",
                    ]
                rows.append((group, *cells))
            table(f"{name}: what is meant", rows)
            if name != "flite":  # It runs the phonemes of a sentence together.
                table(f"{name}: which reading", readings(name))
            if given.details:
                for key, score in scores.items():
                    print(*key, *score.lines, sep="\n  ")
        if given.listen:
            engine = get_engine(name)
            voice = engine.cast_voice(VoiceDesign())
            results = heard(engine, voice, chosen, told, given.out)
            engine.close()
            rows = [("way", "words", "heard spelt out", "sounds wrong", "nearly right")]
            for way in WAYS:
                rated = [r for r in results if r["way"] == way and r["share"] is not None]
                rows.append(
                    (
                        way,
                        str(len(rated)),
                        str(sum(r["spelt"] for r in rated)),
                        f"{sum(min(1, r['share']) for r in rated) / max(1, len(rated)):.0%}",
                        f"{sum(r['share'] < 0.25 for r in rated) / max(1, len(rated)):.0%}",
                    )
                )
            table(f"{name}: what is heard", rows)


if __name__ == "__main__":
    main()
