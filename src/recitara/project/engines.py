"""Shares speech engines between a running job and somebody listening to a voice."""

import threading
import time
from collections.abc import Callable, Iterator, Mapping, Sequence
from contextlib import contextmanager
from dataclasses import dataclass, field

from recitara.domain.clip import AudioClip
from recitara.domain.engine import EngineInfo, EngineStatus
from recitara.domain.voice import EngineVoice, VoiceCard, VoiceDesign
from recitara.ports import SpeechEngine, SpeechRequest


class SharedEngine:
    """An engine that several threads may use.

    It lets through as many requests at a time as the engine allows. Someone who wants to
    hear a voice during a long recording therefore waits for one sentence, not for a book.
    """

    def __init__(self, engine: SpeechEngine) -> None:
        self._engine = engine
        self._slots = threading.BoundedSemaphore(engine.info.capabilities.parallel_requests)

    @property
    def info(self) -> EngineInfo:
        """Static description."""
        return self._engine.info

    def status(self) -> EngineStatus:
        """Whether the engine is usable now."""
        return self._engine.status()

    def voices(self, language: str = "en") -> Sequence[VoiceCard]:
        """Ready-made voices."""
        return self._engine.voices(language)

    def cast_voice(
        self, design: VoiceDesign, *, taken: Sequence[EngineVoice] = (), seed: int = 0
    ) -> EngineVoice:
        """Turn a design into a concrete voice."""
        with self._slots:
            return self._engine.cast_voice(design, taken=taken, seed=seed)

    def synthesise(self, request: SpeechRequest) -> AudioClip:
        """Say it."""
        with self._slots:
            return self._engine.synthesise(request)

    def foretell(self, words: Sequence[str]) -> Mapping[str, str]:
        """Say how it would read words by itself, those it can tell."""
        return self._engine.foretell(words)

    def close(self) -> None:
        """Release models and processes."""
        self._engine.close()


@dataclass
class _Loaded:
    engine: SharedEngine
    users: int = 0
    retired: bool = False
    last_used: float = field(default_factory=time.monotonic)


class EnginePool:
    """Keeps the engine that was used last in memory, and unused ones out of it.

    Loading a model takes seconds and keeping two may take more memory than there is.
    """

    def __init__(self, get_engine: Callable[[str], SpeechEngine]) -> None:
        self._get_engine = get_engine
        self._lock = threading.Lock()
        self._loaded: dict[str, _Loaded] = {}

    @contextmanager
    def use(self, engine_id: str) -> Iterator[SharedEngine]:
        """Borrow an engine. ``auto`` picks the best one available."""
        with self._lock:
            loaded = self._loaded.get(engine_id) or self._load(engine_id)
            loaded.users += 1
        try:
            yield loaded.engine
        finally:
            with self._lock:
                loaded.users -= 1
                loaded.last_used = time.monotonic()
                if loaded.retired and loaded.users == 0:
                    loaded.engine.close()

    def _load(self, engine_id: str) -> _Loaded:
        engine = self._get_engine(engine_id)
        if engine.info.id not in self._loaded:
            self._close_idle()
            self._loaded[engine.info.id] = _Loaded(SharedEngine(engine))
        return self._loaded[engine.info.id]

    def forget(self, engine_id: str) -> None:
        """Close an engine that was removed or given new keys, once nobody uses it."""
        with self._lock:
            loaded = self._loaded.pop(engine_id, None)
            if loaded is not None:
                loaded.retired = True
                if loaded.users == 0:
                    loaded.engine.close()

    def close(self, *, unused_for_s: float = 0) -> bool:
        """Close every engine nobody is using, or has used for some time.

        Returns whether there was one.
        """
        with self._lock:
            before = len(self._loaded)
            self._close_idle(unused_for_s)
            return len(self._loaded) < before

    def _close_idle(self, unused_for_s: float = 0) -> None:
        longest = time.monotonic() - unused_for_s
        for engine_id, loaded in list(self._loaded.items()):
            if loaded.users == 0 and loaded.last_used <= longest:
                loaded.engine.close()
                del self._loaded[engine_id]
