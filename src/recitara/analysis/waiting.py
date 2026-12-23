"""Keeps the user informed, and able to stop, while a question waits for a person."""

from recitara.ports import HandQuestion, Progress


class RepeatedProgress:
    """Passes progress on and can report the latest state again with another message."""

    def __init__(self, progress: Progress) -> None:
        self._progress = progress
        self._latest = ("characters", 0, 1)

    def update(self, stage: str, done: int, total: int, message: str = "") -> None:
        """Report progress. Raises ``CancelledByUserError`` if the user asked to stop."""
        self._latest = (stage, done, total)
        self._progress.update(stage, done, total, message)

    def waits_for(self, question: HandQuestion) -> None:
        """Say which question waits, and what to do about it."""
        if question.refused:
            message = (
                f"The answer to question {question.number} cannot be used. {question.refused} "
                f"Save a better one as {question.answer_file}."
            )
        else:
            message = (
                f"Question {question.number} waits for you. Paste {question.prompt_file} into a "
                f"chat window and save the reply next to it as {question.answer_file.name}."
            )
        self._progress.update(*self._latest, f"{question.note} {message}".strip())
