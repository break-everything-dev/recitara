"""Watching and stopping jobs."""

from collections.abc import Iterator

from recitara.client.calls import ServiceGoneError, at, understood
from recitara.client.streams import StreamCalls
from recitara.contract.jobs import Job
from recitara.contract.requests import AnswerRequest


class JobCalls(StreamCalls):
    """``/api/jobs``."""

    def jobs(self, subject: str = "") -> list[Job]:
        """List recent jobs, newest first, optionally of one project or engine only."""
        return self._get(list[Job], at("jobs"), {"subject": subject} if subject else None)

    def job(self, job: str) -> Job:
        """Return the state of a job."""
        return self._get(Job, at("jobs", job))

    def cancel(self, job: str) -> Job:
        """Ask a job to stop. A running one stops at its next step; finished work is kept."""
        return self._send("DELETE", Job, at("jobs", job))

    def answer(self, job: str, text: str) -> Job:
        """Hand in the answer to a job's question."""
        return self._send("POST", Job, at("jobs", job, "answer"), AnswerRequest(text=text))

    def follow(self, job: str) -> Iterator[Job]:
        """Yield a job whenever it changes, the finished one last.

        Raises ``ServiceGoneError`` if the service stops before the job is finished.
        """
        cut_off: ServiceGoneError | None = None
        try:
            for _, data in self._stream(at("jobs", job, "events")):
                state = understood(Job, data)
                yield state
                if state.finished:
                    return
        except ServiceGoneError as error:
            cut_off = error
        raise ServiceGoneError(
            "The background service stopped while it was working. Start the same thing again: "
            "finished work is kept."
        ) from cut_off

    def finish(self, job: str) -> Job:
        """Wait until a job is finished and return its last state."""
        *_, last = self.follow(job)
        return last
