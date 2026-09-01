from typing import Optional, Callable
from dataclasses import dataclass
from enum import Enum
from soundwave.library.database.database import Song


class PlayerState(Enum):
    STOPPED = "stopped"
    PLAYING = "playing"
    PAUSED  = "paused"


@dataclass
class PlaybackPosition:
    current:  int  # nanoseconds
    duration: int  # nanoseconds

    @property
    def current_ns(self) -> int:
        return self.current

    @property
    def position_ns(self) -> int:
        return self.current

    @property
    def duration_ns(self) -> int:
        return self.duration

    @property
    def current_seconds(self) -> float:
        return self.current / 1e9

    @property
    def duration_seconds(self) -> float:
        return self.duration / 1e9

    @property
    def progress(self) -> float:
        if self.duration == 0:
            return 0.0
        return min(1.0, self.current / self.duration)


StateChangeCallback = Callable[[PlayerState], None]
SongChangeCallback  = Callable[[Optional[Song]], None]
PositionCallback    = Callable[[PlaybackPosition], None]
EosCallback         = Callable[[], None]
