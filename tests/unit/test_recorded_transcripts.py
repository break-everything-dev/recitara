"""How often the transcript check is right, on what Whisper really wrote.

The clips were read by Kokoro and Piper in 104 voices from The Canterville Ghost; about
half were then damaged on purpose. See docs/validation.md for how to interpret the rates.
"""

import json
from collections import Counter, defaultdict
from pathlib import Path

import pytest

from recitara.domain.report import Verdict
from recitara.validation.transcript import check_transcript

RECORDED = Path(__file__).parent / "data" / "transcripts.json"
FAITHFUL = ""


@pytest.fixture(scope="module")
def verdicts() -> dict[str, Counter[Verdict]]:
    """Verdicts by kind of damage."""
    counts: dict[str, Counter[Verdict]] = defaultdict(Counter)
    for clip in json.loads(RECORDED.read_text(encoding="utf-8")):
        check = check_transcript(clip["page"], clip["heard"], min_match=0.9)
        counts[clip["damage"]][check.verdict] += 1
    return counts


def test_faithful_readings_are_almost_never_rejected(
    verdicts: dict[str, Counter[Verdict]],
) -> None:
    faithful = verdicts[FAITHFUL]
    assert faithful.total() >= 170
    assert faithful[Verdict.FAIL] <= 1
    assert faithful[Verdict.WARN] <= 12


def test_gross_faults_are_almost_never_missed(verdicts: dict[str, Counter[Verdict]]) -> None:
    gross = {k: v for k, v in verdicts.items() if k not in (FAITHFUL, "word dropped")}
    assert sum(counts.total() for counts in gross.values()) >= 180
    missed = {
        k: v.total() - v[Verdict.FAIL] for k, v in gross.items() if v[Verdict.FAIL] < v.total()
    }
    assert sum(missed.values()) <= 4, missed


def test_most_single_dropped_words_are_noticed(verdicts: dict[str, Counter[Verdict]]) -> None:
    dropped = verdicts["word dropped"]
    assert dropped.total() >= 25
    assert dropped[Verdict.PASS] <= 5
