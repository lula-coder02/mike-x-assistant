# Mike X Assistant — built by Lula Coder
"""Voice-chat streaming layer for Mike X Assistant.

Streaming is done by the assistant (userbot) account through the modern
pytgcalls / ntgcalls stack — a plain Bot API bot cannot join voice chats.

Tracks stream DIRECTLY from their URL — playback starts within
seconds. A download-first variant ran briefly on 2026-12-01 (the
track was fetched to a temp file, then the file was streamed); it
was solid but a song took minutes to start, so the owner ordered
direct streaming back the same night.
"""
import logging

from .queue_manager import queues

log = logging.getLogger("mike.call")

_call = None          # pytgcalls.PyTgCalls instance
_assistant = None     # pyrogram Client for the assistant account
_on_track_end = None  # async callback(chat_id) set by the music handler


def set_track_end_callback(cb):
    global _on_track_end
    _on_track_end = cb


def _patch_tgcalls_compat():
    """Compatibility aliases for py-tgcalls 2.2.7 on Kurigram (layer 227).

    py-tgcalls was written against an older Telegram layer and reads
    .chat_id in two places where Kurigram no longer provides it:
    - on raw message peers: PeerChannel only carries .channel_id, so
      channel service updates (member removed etc.) crashed its raw
      handler with AttributeError;
    - on UpdateGroupCall: layer 227 moved the chat into .peer, so
      voice-chat updates crashed the same way.
    Both aliases below hand py-tgcalls the raw chat id it expects."""
    try:
        from pyrogram.raw.types import (PeerChannel, PeerChat, PeerUser,
                                        UpdateGroupCall)

        if not hasattr(PeerChannel, "chat_id"):
            PeerChannel.chat_id = property(lambda self: self.channel_id)

        if not hasattr(UpdateGroupCall, "chat_id"):
            def _group_call_chat_id(self):
                peer = self.peer
                if isinstance(peer, PeerChannel):
                    return peer.channel_id
                if isinstance(peer, PeerChat):
                    return peer.chat_id
                if isinstance(peer, PeerUser):
                    return peer.user_id
                return 0

            UpdateGroupCall.chat_id = property(_group_call_chat_id)
    except Exception:
        pass


async def init_call(assistant_client):
    """Start pytgcalls on the assistant client. Returns True on success."""
    global _call, _assistant
    _assistant = assistant_client
    if assistant_client is None:
        log.warning("no assistant session — VC streaming disabled")
        return False
    try:
        _patch_tgcalls_compat()
        from pytgcalls import PyTgCalls

        _call = PyTgCalls(assistant_client)
        _register_end_handler()
        await _call.start()
        log.info("pytgcalls started on assistant account")
        return True
    except Exception as e:
        log.warning("pytgcalls could not start: %s", e)
        _call = None
        return False


def _register_end_handler():
    try:
        from pytgcalls import filters as call_filters
        from pytgcalls.types import Update

        @_call.on_update(call_filters.stream_end())
        async def _ended(_, update: Update):  # noqa: ANN001
            chat_id = update.chat_id
            if _on_track_end:
                await _on_track_end(chat_id)
    except Exception as e:
        log.warning("stream-end handler not registered: %s", e)


def _stream(url: str, video: bool, seek: int = 0, speed: float = 1.0):
    from pytgcalls.types import AudioQuality, MediaStream, VideoQuality

    ffmpeg_params = ""
    filters = []
    if speed and speed != 1.0:
        filters.append(f"atempo={speed}")
    if filters:
        ffmpeg_params = "-af " + ",".join(filters)
    if video:
        return MediaStream(
            url,
            audio_parameters=AudioQuality.HIGH,
            video_parameters=VideoQuality.HD_720p,
            ffmpeg_parameters=ffmpeg_params or None,
        )
    return MediaStream(
        url,
        audio_parameters=AudioQuality.HIGH,
        video_flags=MediaStream.Flags.IGNORE,
        ffmpeg_parameters=ffmpeg_params or None,
    )


async def play_stream(chat_id: int, url: str, video: bool = False,
                      seek: int = 0, speed: float = 1.0) -> bool:
    """Join/start the VC in chat_id and stream url. False if VC unavailable."""
    if _call is None:
        return False
    if not queues.state(chat_id).playing:
        # Cold start. The previous session in this chat ended with
        # leave_call (track end with an empty queue, skip-to-empty
        # or /stop all leave), and a bare play() after that can bind
        # the media to the already-discarded group call: no error,
        # "streaming" is logged, the now-playing card shows — but
        # the assistant never really joins and nothing is heard
        # (ANIME ELECTRIC, 2026-12-01: a playlist played right
        # after a song had ended, then a silent /play after /stop).
        # Leaving once more first clears the stale call state, so
        # the play below makes a genuinely fresh join.
        try:
            await _call.leave_call(chat_id)
        except Exception:
            pass
    stream = _stream(url, video, seek=seek, speed=speed)
    if seek:
        # ntgcalls honours an input seek via ffmpeg -ss parameters
        stream = _stream(url, video, speed=speed)
        try:
            stream.ffmpeg_parameters = f"-ss {seek} " + (stream.ffmpeg_parameters or "")
        except Exception:
            pass
    try:
        await _call.play(chat_id, stream)
    except Exception as e:
        log.error("play failed in chat %s: %s", chat_id, e)
        return False
    log.info("streaming in chat %s (direct URL)", chat_id)
    return True


async def change_stream(chat_id: int, url: str, video: bool = False,
                        seek: int = 0, speed: float = 1.0) -> bool:
    if _call is None:
        return False
    try:
        await _call.play(chat_id, _stream(url, video, seek=seek, speed=speed))
    except Exception as e:
        log.error("stream change failed in chat %s: %s", chat_id, e)
        return False
    log.info("streaming in chat %s (direct URL)", chat_id)
    return True


async def pause(chat_id: int) -> bool:
    if _call is None:
        return False
    await _call.pause(chat_id)
    queues.state(chat_id).paused = True
    return True


async def resume(chat_id: int) -> bool:
    if _call is None:
        return False
    await _call.resume(chat_id)
    queues.state(chat_id).paused = False
    return True


async def stop(chat_id: int) -> bool:
    if _call is None:
        return False
    try:
        await _call.leave_call(chat_id)
    except Exception:
        pass
    queues.clear(chat_id)
    return True


def is_streaming(chat_id: int) -> bool:
    return queues.state(chat_id).playing
