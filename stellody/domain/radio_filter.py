"""What Radio mode's Filter asks of every station search (RADIO.md section 17).

Language, one genre, codec and a minimum bitrate (Oliver's rulings, items 13,
31 and 32). Country is not among them: the flags choose it (item 14). A
filter lasts until it is cleared (item 33), so it is applied to each country's
search as that country is chosen, not kept inside one search.
"""

from __future__ import annotations

from dataclasses import dataclass, replace

from stellody.domain.radio import StationQuery

# The minimum bitrates offered, in kbps; nought asks nothing (item 32).
ANY_BITRATE = 0
BITRATE_STEPS = (ANY_BITRATE, 64, 128, 192, 256, 320)
KBPS = "{kbps} kbps"


def capitalised(name: str) -> str:
    """A directory's name as shown: its first letter upper case, the rest kept.

    The directory answers names lower case ("english", "jazz"); only the first
    letter is raised, so a name already cased ("MP3", "AAC+") is left alone.
    """
    return name[:1].upper() + name[1:]


@dataclass(frozen=True, slots=True)
class StationFilter:
    """One filter; an empty field asks nothing of that field."""

    language: str = ""
    genre: str = ""
    codec: str = ""
    bitrate_min: int = ANY_BITRATE

    def __post_init__(self) -> None:
        """Refuse a bitrate that is not one of the steps offered."""
        if self.bitrate_min not in BITRATE_STEPS:
            raise ValueError(f"not a bitrate step: {self.bitrate_min}")

    @property
    def is_open(self) -> bool:
        """True when it asks nothing, so every station passes."""
        return self == StationFilter()

    def applied_to(self, query: StationQuery) -> StationQuery:
        """The search asking what this filter asks as well (FR-R67)."""
        return replace(
            query,
            language=self.language,
            tags=(self.genre,) if self.genre else (),
            codec=self.codec,
            bitrate_min=self.bitrate_min,
        )

    def worded(self) -> str:
        """What it asks for, as a listener would say it; empty when open."""
        named = [capitalised(name) for name in (self.genre, self.language, self.codec)]
        if self.bitrate_min != ANY_BITRATE:
            named.append(f"at least {KBPS.format(kbps=self.bitrate_min)}")
        return ", ".join(word for word in named if word)
