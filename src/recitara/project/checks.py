"""What a person says about lines the checks were unsure of."""

from recitara.contract.errors import NotFoundError
from recitara.domain.report import ChapterReport, ClipReport
from recitara.project.workspace import Workspace


class Checks:
    """Use cases around the chapter reports."""

    def __init__(self, workspace: Workspace) -> None:
        self._ws = workspace

    def accept(
        self, project_id: str, chapter: int, utterance_id: str, *, accepted: bool = True
    ) -> ChapterReport:
        """Note that somebody listened to a line and found it fine, or take that back."""
        project = self._ws.store.open(project_id)
        with project.changing():
            report = project.report(chapter)
            if report is None:
                raise NotFoundError("This chapter has not been recorded yet.")
            if all(clip.utterance_id != utterance_id for clip in report.clips):
                raise NotFoundError(f"There is no line “{utterance_id}” in this report.")
            clips = tuple(
                clip.model_copy(update={"accepted": accepted})
                if clip.utterance_id == utterance_id
                else clip
                for clip in report.clips
            )
            report = report.model_copy(update={"clips": clips})
            project.save_report(report)
        return report


def keep_acceptance(before: ChapterReport | None, after: ChapterReport) -> ChapterReport:
    """Carry acceptances over to a new recording, for the takes that are still the same."""
    if before is None:
        return after
    fine = {_take(clip) for clip in before.clips if clip.accepted}
    clips = tuple(
        clip.model_copy(update={"accepted": True}) if _take(clip) in fine else clip
        for clip in after.clips
    )
    return after.model_copy(update={"clips": clips})


def _take(clip: ClipReport) -> tuple[object, ...]:
    if clip.take_id:
        return (clip.take_id,)
    # Recorded before takes had a name. Another take of the same words never has the same
    # length and levels to the last digit, and the same take is always measured alike.
    sound = clip.audibility
    return clip.speaker, clip.expected, clip.duration_s, sound.loudness_db, sound.peak_db
