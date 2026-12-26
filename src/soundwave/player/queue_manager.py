"""Gestor de cola de reproducción para Soundwave."""

from enum import Enum
from typing import Optional
import random

from soundwave.core.rust_bridge import create_rust_queue_manager, is_rust_enabled
from soundwave.library.database.database import Song


class RepeatMode(Enum):
    NONE = "none"
    OFF  = "none"
    ALL  = "all"
    ONE  = "one"


class QueueManager:
    def __init__(self):
        self._rust_qm = create_rust_queue_manager()
        self._queue: list[Song] = []
        self._original_queue: list[Song] = []
        self._current_index: int = -1
        self._repeat_mode = RepeatMode.NONE
        self._shuffle: bool = False

    def _rq(self):
        if is_rust_enabled() and self._rust_qm is not None:
            return self._rust_qm
        return None

    @property
    def queue(self) -> list[Song]:
        rq = self._rq()
        if rq is not None:
            return list(rq.queue)
        return self._queue

    @property
    def original_queue(self) -> list[Song]:
        rq = self._rq()
        if rq is not None:
            return list(rq.original_queue)
        return self._original_queue

    @property
    def current_index(self) -> int:
        rq = self._rq()
        if rq is not None:
            return int(rq.current_index)
        return self._current_index

    @current_index.setter
    def current_index(self, index: int):
        rq = self._rq()
        if rq is not None:
            rq.current_index = int(index)
        self._current_index = index

    @property
    def repeat_mode(self) -> RepeatMode:
        rq = self._rq()
        if rq is not None:
            val = rq.repeat_mode
            if val == "all":
                return RepeatMode.ALL
            if val == "one":
                return RepeatMode.ONE
            return RepeatMode.NONE
        return self._repeat_mode

    @repeat_mode.setter
    def repeat_mode(self, mode: RepeatMode):
        rq = self._rq()
        if rq is not None:
            rq.repeat_mode = mode.value
        self._repeat_mode = mode

    @property
    def shuffle(self) -> bool:
        rq = self._rq()
        if rq is not None:
            return bool(rq.shuffle)
        return self._shuffle

    @shuffle.setter
    def shuffle(self, enabled: bool):
        rq = self._rq()
        if rq is not None:
            rq.shuffle = bool(enabled)
        self._shuffle = enabled

    def get_current_song(self) -> Optional[Song]:
        rq = self._rq()
        if rq is not None:
            return rq.get_current_song()
        if 0 <= self._current_index < len(self._queue):
            return self._queue[self._current_index]
        return None

    def set_queue(self, songs: list[Song], start_index: int = 0) -> Optional[Song]:
        rq = self._rq()
        if rq is not None:
            return rq.set_queue(list(songs), int(start_index))
        self._original_queue = list(songs)
        if self._shuffle:
            shuffled = list(songs)
            if shuffled and 0 <= start_index < len(shuffled):
                current_song = shuffled.pop(start_index)
                random.shuffle(shuffled)
                shuffled.insert(0, current_song)
                self._queue = shuffled
                self._current_index = 0
            else:
                self._queue = shuffled
                self._current_index = start_index if self._queue else -1
        else:
            self._queue = list(songs)
            self._current_index = start_index if self._queue else -1

        return self.get_current_song()

    def play_index(self, index: int) -> Optional[Song]:
        rq = self._rq()
        if rq is not None:
            return rq.play_index(int(index))
        if 0 <= index < len(self._queue):
            self._current_index = index
            return self._queue[index]
        return None

    def add_to_queue(self, song: Song):
        rq = self._rq()
        if rq is not None:
            rq.add_to_queue(song)
            return
        self._original_queue.append(song)
        self._queue.append(song)
        if self._current_index < 0:
            self._current_index = 0

    def play_next(self, song: Song, current_song: Optional[Song]):
        rq = self._rq()
        if rq is not None:
            rq.play_next(song, current_song)
            return
        if not self._queue:
            self.add_to_queue(song)
            return

        idx = self._current_index + 1
        self._queue.insert(idx, song)

        # Insert in original queue too
        if current_song and current_song in self._original_queue:
            try:
                orig_idx = self._original_queue.index(current_song) + 1
                self._original_queue.insert(orig_idx, song)
            except ValueError:
                self._original_queue.insert(idx, song)
        else:
            self._original_queue.insert(idx, song)

    def reorder_queue(self, songs: list[Song], current_song: Optional[Song]):
        rq = self._rq()
        if rq is not None:
            rq.reorder_queue(list(songs), current_song)
            return
        self._queue = list(songs)
        if not self._shuffle:
            self._original_queue = list(songs)
        if current_song and current_song in self._queue:
            try:
                self._current_index = self._queue.index(current_song)
            except ValueError:
                self._current_index = -1
        else:
            self._current_index = -1

    def remove_from_queue(self, index: int):
        rq = self._rq()
        if rq is not None:
            rq.remove_from_queue(int(index))
            return
        if 0 <= index < len(self._queue):
            removed_song = self._queue.pop(index)
            if removed_song in self._original_queue:
                self._original_queue.remove(removed_song)
            if index <= self._current_index:
                self._current_index = max(-1, self._current_index - 1)

    def clear_queue(self):
        rq = self._rq()
        if rq is not None:
            rq.clear_queue()
            return
        self._queue.clear()
        self._original_queue.clear()
        self._current_index = -1

    def toggle_shuffle(self, current_song: Optional[Song]):
        rq = self._rq()
        if rq is not None:
            rq.toggle_shuffle(current_song)
            return
        self._shuffle = not self._shuffle
        if not self._queue:
            return

        if self._shuffle:
            if not self._original_queue:
                self._original_queue = list(self._queue)
            
            shuffled = list(self._queue)
            if current_song and current_song in shuffled:
                idx = shuffled.index(current_song)
                shuffled.pop(idx)
                random.shuffle(shuffled)
                shuffled.insert(0, current_song)
                self._current_index = 0
            else:
                random.shuffle(shuffled)
                self._current_index = 0 if shuffled else -1
            self._queue = shuffled
        else:
            if self._original_queue:
                self._queue = list(self._original_queue)
                if current_song and current_song in self._queue:
                    self._current_index = self._queue.index(current_song)
                else:
                    self._current_index = 0

    def get_next_index(self) -> int:
        rq = self._rq()
        if rq is not None:
            return int(rq.get_next_index())
        if not self._queue:
            return -1
        next_idx = self._current_index + 1
        if next_idx >= len(self._queue):
            if self._repeat_mode == RepeatMode.ALL:
                return 0
            else:
                return -1
        return next_idx

    def get_previous_index(self) -> int:
        rq = self._rq()
        if rq is not None:
            return int(rq.get_previous_index())
        if not self._queue:
            return -1
        prev_idx = self._current_index - 1
        if prev_idx < 0:
            if self._repeat_mode == RepeatMode.ALL:
                return len(self._queue) - 1
            else:
                return 0
        return prev_idx
