# Mike X Assistant — built by Lula Coder
"""Per-chat playback queues for Mike X Assistant."""
import random
from dataclasses import dataclass, field

from .music_api import Track


@dataclass
class ChatState:
    queue: list[Track] = field(default_factory=list)  # upcoming tracks
    current: Track | None = None
    playing: bool = False
    paused: bool = False
    loop: int = 0          # 0 = off, 1 = loop current, 2 = loop queue
    speed: float = 1.0
    position: int = 0      # seconds, for seek display
    channel_id: int | None = None  # channelplay target


class QueueManager:
    def __init__(self):
        self._chats: dict[int, ChatState] = {}

    def state(self, chat_id: int) -> ChatState:
        return self._chats.setdefault(chat_id, ChatState())

    def enqueue(self, chat_id: int, track: Track) -> int:
        st = self.state(chat_id)
        st.queue.append(track)
        return len(st.queue)  # 1-based position in upcoming queue

    def next_track(self, chat_id: int) -> Track | None:
        st = self.state(chat_id)
        if st.loop == 1 and st.current is not None:
            return st.current
        if st.loop == 2 and st.current is not None:
            st.queue.append(st.current)
        if st.queue:
            st.current = st.queue.pop(0)
        else:
            st.current = None
        st.position = 0
        st.paused = False
        st.playing = st.current is not None
        return st.current

    def start(self, chat_id: int, track: Track) -> None:
        st = self.state(chat_id)
        st.current = track
        st.playing = True
        st.paused = False
        st.position = 0

    def shuffle(self, chat_id: int) -> int:
        st = self.state(chat_id)
        random.shuffle(st.queue)
        return len(st.queue)

    def clear(self, chat_id: int) -> None:
        st = self.state(chat_id)
        st.queue.clear()
        st.current = None
        st.playing = False
        st.paused = False
        st.position = 0

    def active_chats(self) -> list[int]:
        return [cid for cid, st in self._chats.items() if st.playing]


queues = QueueManager()
