"""Turns a job into what a person waiting for it wants to know."""

from datetime import datetime

from recitara.contract.jobs import Job, JobKind, JobState

DOING = {
    JobKind.ANALYSE: "Reading the book",
    JobKind.RENDER: "Recording",
    JobKind.EXPORT: "Writing the files",
    JobKind.MAKE: "Making the audiobook",
    JobKind.INSTALL_ENGINE: "Installing",
    JobKind.DOWNLOAD: "Downloading",
}

DONE = {
    JobKind.ANALYSE: "The book has been read.",
    JobKind.RENDER: "The recording is finished.",
    JobKind.EXPORT: "The files are ready.",
    JobKind.MAKE: "The audiobook is ready.",
    JobKind.INSTALL_ENGINE: "Installed and ready to use.",
    JobKind.DOWNLOAD: "It is on this computer now.",
}


_FETCHING = "Downloading what is missing"
"""Voices, and what listens to them, are fetched before anything else is done."""


def _is_fetching(job: Job) -> bool:
    return job.stage == "download" and current_kind(job) in {JobKind.RENDER, JobKind.MAKE}


def current_kind(job: Job) -> JobKind:
    """Return what is being done now, in a job that does several things."""
    return job.step.kind if job.step else job.kind


def time_left(seconds: float | None) -> str:
    """Return "about 5 min left", or nothing while nobody can know."""
    words = _duration(seconds)
    return f"{words} left" if words else ""


def _duration(seconds: float | None) -> str:
    if seconds is None:
        return ""
    if seconds < 50:
        return "less than a minute"
    minutes = int(seconds / 60 + 0.5)
    if minutes < 60:
        return f"about {minutes} min"
    hours = seconds / 3600
    return f"about {f'{hours:.1f}'.removesuffix('.0') if hours < 10 else int(hours + 0.5)} h"


def describe_job(job: Job) -> str:
    """Say where a job is, in a few words or with the reason why it stopped."""
    match job.state:
        case JobState.QUEUED:
            return "Waiting for another job to finish"
        case JobState.RUNNING:
            if job.question:
                return "Waiting for your answer"
            return _FETCHING if _is_fetching(job) else DOING[current_kind(job)]
        case JobState.SUCCEEDED:
            return DONE[job.kind]
        case JobState.CANCELLED:
            return "Stopped. What was finished is kept."
        case JobState.FAILED:
            return job.error or "It stopped because of a problem."


def progress_line(job: Job, now: datetime) -> str:
    """Return "42 %, about 5 min left" for next to a bar, as much of it as is known."""
    if job.finished or job.question or job.total == 0 or job.state is JobState.QUEUED:
        return ""
    known = (f"{int(job.share * 100)} %", time_left(job.seconds_left(now)))
    return ", ".join(part for part in known if part)


_ABOUT_NO_BOOK = frozenset({JobKind.INSTALL_ENGINE, JobKind.DOWNLOAD})

_ON_A_BOOK = {
    JobKind.ANALYSE: "Reading “{}”",
    JobKind.RENDER: "Recording “{}”",
    JobKind.EXPORT: "Writing the files of “{}”",
    JobKind.MAKE: "Making “{}”",
    JobKind.INSTALL_ENGINE: "Installing {}",
    JobKind.DOWNLOAD: "Downloading {}",
}


def headline(job: Job, title: str) -> str:
    """Return "Recording “Emma”", for places that are not about this book alone."""
    words = _ON_A_BOOK[current_kind(job)].format(title)
    if job.question:
        return f"{words}: waiting for your answer"
    return f"{words}: waiting for its turn" if job.state is JobState.QUEUED else words


def tray_line(job: Job, title: str, now: datetime) -> str:
    """Return "Recording “Emma”, 42 %, about 20 minutes left"."""
    progress = progress_line(job, now).replace(" min left", " minutes left")
    progress = progress.replace(" 1 minutes", " 1 minute").replace(" h left", " hours left")
    return ", ".join(part for part in (headline(job, title), progress) if part)


def announcement(job: Job, title: str) -> tuple[str, str]:
    """Return the title and the text of a notification about a job that needs a look."""
    if job.question and job.question.refused:
        return f"Your answer about “{title}” cannot be used", job.question.refused
    if job.question:
        return (
            f"“{title}” has a question for you",
            "Copy it to your chat and paste the answer back, and the reading goes on.",
        )
    if job.state is JobState.FAILED:
        what = current_kind(job).words
        name = title if job.kind in _ABOUT_NO_BOOK else f"“{title}”"
        return f"{what.capitalize()} {name} stopped", describe_job(job)
    if job.kind is JobKind.INSTALL_ENGINE:
        return f"{title} is installed", "You can record with it now."
    if job.kind is JobKind.DOWNLOAD:
        return f"{title[:1].upper()}{title[1:]}: downloaded", "It stays on this computer."
    summary = job.result.summary if job.result else ""
    heads = {
        JobKind.ANALYSE: "“{}” has been read",
        JobKind.RENDER: "“{}” is recorded",
        JobKind.EXPORT: "The files of “{}” are ready",
        JobKind.MAKE: "“{}” is ready to hear",
    }
    return heads[job.kind].format(title), summary
