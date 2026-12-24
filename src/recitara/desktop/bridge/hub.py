"""What every page may use: one of each for the whole window."""

from dataclasses import dataclass, field

from recitara.desktop.bridge.appearance import Appearance
from recitara.desktop.bridge.audiobook import Audiobook
from recitara.desktop.bridge.jobs import Jobs
from recitara.desktop.bridge.link import Link
from recitara.desktop.bridge.loudspeaker import Loudspeaker
from recitara.desktop.bridge.missing_voices import MissingVoices
from recitara.desktop.bridge.navigation import Navigation
from recitara.desktop.bridge.notices import Notices
from recitara.desktop.bridge.services import Services
from recitara.desktop.places import PlaceStore
from recitara.desktop.preferences import PreferenceStore


@dataclass(frozen=True)
class Hub:
    """Handed to the bridge of every page."""

    link: Link
    preferences: PreferenceStore
    appearance: Appearance
    jobs: Jobs = field(init=False)
    services: Services = field(init=False)
    notices: Notices = field(init=False)
    navigation: Navigation = field(init=False)
    loudspeaker: Loudspeaker = field(init=False)
    audiobook: Audiobook = field(init=False)

    def __post_init__(self) -> None:
        """Make what belongs to the link."""
        loudspeaker = Loudspeaker(self.link, self.preferences)
        places = PlaceStore(self.preferences.folder)
        jobs = Jobs(self.link)
        made = {
            "jobs": jobs,
            "services": Services(self.link, jobs),
            "notices": Notices(),
            "navigation": Navigation(),
            "loudspeaker": loudspeaker,
            "audiobook": Audiobook(self.link, loudspeaker, places),
        }
        for name, value in made.items():
            object.__setattr__(self, name, value)
        self.loudspeaker.failed.connect(self.notices.problem)
        missing = MissingVoices(self.link, jobs, self.notices)
        self.loudspeaker.voiceless.connect(missing.explain)

    def close(self) -> None:
        """Be quiet, look away and hang up."""
        self.loudspeaker.stop()
        self.appearance.close()
        self.link.close()
