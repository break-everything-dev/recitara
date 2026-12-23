"""Names and unusual words: how they are said."""

from urllib.parse import quote

from fastapi import APIRouter, Response

from recitara.contract.words import HearWordRequest, WordChange, WordInfo
from recitara.project.listening import to_wav
from recitara.service.deps import StudioDep, media, wav

router = APIRouter(prefix="/projects/{project_id}/words", tags=["words"])


@router.get("")
def list_words(studio: StudioDep, project_id: str) -> list[WordInfo]:
    """List names and unusual words, doubtful and frequent ones first."""
    return studio.words.all(project_id)


@router.patch("")
def change_word(studio: StudioDep, project_id: str, change: WordChange) -> list[WordInfo]:
    """Have a word said differently, or forget what was decided. Returns the whole list."""
    studio.words.decide(project_id, change.word, change.said)
    return studio.words.all(project_id)


@router.post("/hear", response_class=Response, responses=media("audio/wav"))
def hear_word(studio: StudioDep, project_id: str, request: HearWordRequest) -> Response:
    """Hear a word from the narrator. `X-Recitara-Text` holds what is said, percent-encoded."""
    audition = studio.listening.word(
        project_id, request.word, said=request.said, in_sentence=request.in_sentence
    )
    answer = wav(to_wav(audition.clip))
    answer.headers["X-Recitara-Text"] = quote(audition.text)
    return answer
