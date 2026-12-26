import os
from pathlib import Path
from dataclasses import dataclass, field, asdict
from typing import Optional


DB_DIR = Path(os.environ.get("XDG_DATA_HOME", Path.home() / ".local" / "share")) / "soundwave"
DB_PATH = DB_DIR / "library.db"

UNKNOWN_ARTIST = "Artista desconocido"
UNKNOWN_ALBUM = "Álbum desconocido"
VARIOUS_ARTISTS = "Varios artistas"
NO_GENRE = "Sin género"


@dataclass
class Song:
    id: Optional[int] = None
    filepath: str = ""
    title: str = ""
    artist: str = ""
    album: str = ""
    album_artist: str = ""
    track_number: int = 0
    disc_number: int = 1
    duration: float = 0.0
    genre: str = ""
    year: int = 0
    composer: str = ""
    has_embedded_art: bool = False
    art_mime: str = ""
    file_size: int = 0
    modified_at: float = 0.0
    added_at: float = 0.0
    play_count: int = 0
    last_played: Optional[float] = None
    rating: int = 0
    replaygain_track_gain: float = 0.0
    replaygain_album_gain: float = 0.0
    waveform_data: str = ""

    @property
    def display_title(self) -> str:
        return self.title or Path(self.filepath).stem

    @property
    def display_artist(self) -> str:
        return self.artist or UNKNOWN_ARTIST

    @property
    def display_album(self) -> str:
        return self.album or UNKNOWN_ALBUM

    @property
    def is_favorite(self) -> bool:
        return (self.rating or 0) >= 4

    def asdict(self) -> dict:
        return {k: v for k, v in asdict(self).items() if k != "id"}


@dataclass
class Playlist:
    id: Optional[int] = None
    name: str = ""
    song_ids: list[int] = field(default_factory=list)
    created_at: float = 0.0
    modified_at: float = 0.0
