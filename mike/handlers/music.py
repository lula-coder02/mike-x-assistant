# Mike X Assistant — built by Lula Coder
"""Music commands for Mike X Assistant — wired to the queue + VC layer."""
import asyncio
import logging

from pyrogram import filters
from pyrogram.enums import ChatMemberStatus
from pyrogram.errors import UserAlreadyParticipant
from pyrogram.types import Message

from .. import call, db
from ..font import fx
from ..helpers import args_of, can_use_music, check_force_join
from ..keyboards import DANGER, PRIMARY, SUCCESS, btn, markup
from ..music_api import _is_cover_version, music_api
from ..queue_manager import queues

log = logging.getLogger("mike.music")

_play_locks: dict[int, asyncio.Lock] = {}


def _lock_for(chat_id: int) -> asyncio.Lock:
    """One lock per chat for everything that touches the voice
    stream (play, pick, skip, track-end advance).

    Two /play commands landing together used to race: both
    searched, both started streams, one SEARCHING card stayed
    stuck forever, and the loser's stream-end then stopped the
    winner mid-song (ANIME ELECTRIC, 2026-12-01). Serializing
    per chat makes the second command wait its turn and simply
    enqueue, the way it should."""
    lock = _play_locks.get(chat_id)
    if lock is None:
        lock = _play_locks[chat_id] = asyncio.Lock()
    return lock


def player_keyboard(chat_id: int):
    return markup([
        [btn("⏸", callback_data=f"mike:pause:{chat_id}", style=PRIMARY),
         btn("▶️", callback_data=f"mike:resume:{chat_id}", style=SUCCESS),
         btn("⏭", callback_data=f"mike:skip:{chat_id}", style=PRIMARY),
         btn("⏹", callback_data=f"mike:stop:{chat_id}", style=SUCCESS)],
        [btn(fx("ᴅᴇᴠᴇʟᴏᴘᴇʀ"), url="https://www.instagram.com/mr_lulacoder",
             style=DANGER)],
    ])


_assistant_me = None


async def _get_assistant_me():
    """The assistant account's own user object (cached). None when
    the assistant is offline."""
    global _assistant_me
    if _assistant_me is None:
        # call._assistant is set by init_call in every call.py version
        # (old and new), so no call.py change is needed for this.
        assistant = getattr(call, "_assistant", None)
        if assistant is None:
            return None
        try:
            _assistant_me = await assistant.get_me()
        except Exception:
            return None
    return _assistant_me


def _assistant_notice(me):
    """(text, keyboard) explaining that the assistant account must
    be added to the group — written for strangers who have never
    heard of an assistant account."""
    mention = f"[{me.first_name}](tg://user?id={me.id})"
    text = (fx("to play music, my assistant ") + mention
            + fx(" must be in this group — he is the one who joins "
                 "the voice chat. an admin, please add him to the "
                 "group, then try ") + "<code>/play</code>"
            + fx(" again."))
    # The button must always be there. A tg://user?id= link opens
    # the assistant's profile even when the account has no @username
    # — with a t.me/<username> link an account without a username
    # left this notice buttonless, and the stranger reading it had
    # no way to add the assistant at all.
    kb = markup([[btn(fx("add the assistant"),
                      url=f"tg://user?id={me.id}",
                      style=PRIMARY)]])
    return text, kb


async def _assistant_in_chat(assistant, target_id: int) -> bool:
    """Ask the assistant itself whether it is inside the chat.

    A self-check (participant "me") needs no access hash, while
    the bot cannot even resolve the assistant's peer on a fresh
    session — asking the bot threw PEER_ID_INVALID and was
    misread as "not in the group" for groups the assistant had
    never left (Railway log, 2026-11-30). If the first check
    fails to resolve the chat, the assistant's dialogs are
    warmed once and the check retried."""
    for attempt in (1, 2):
        try:
            member = await assistant.get_chat_member(target_id, "me")
        except Exception:
            if attempt == 1:
                try:
                    async for _ in assistant.get_dialogs(limit=100):
                        pass
                except Exception:
                    pass
                continue
            return False
        status = member.status
        if status in (ChatMemberStatus.LEFT, ChatMemberStatus.BANNED):
            return False
        if status == ChatMemberStatus.RESTRICTED:
            return bool(getattr(member, "is_member", True))
        return True
    return False


async def _try_join(assistant, link, target_id: int) -> bool:
    try:
        await assistant.join_chat(link)
        log.info("assistant joined %s via invite link", target_id)
        # A just-joined session can hold a useless peer entry for
        # the chat, and the first play then dies with
        # CHANNEL_INVALID on channels.GetChannels (ANIME ELECTRIC,
        # 2026-12-01, ten seconds after a successful join). One
        # dialogs fetch after joining stores the channel with its
        # real access hash, so the first play itself works.
        try:
            async for _ in assistant.get_dialogs(limit=100):
                pass
        except Exception:
            pass
        return True
    except UserAlreadyParticipant:
        return True
    except Exception as e:
        log.info("assistant link-join failed in %s: %s", target_id, e)
        return False


async def _ensure_assistant(bot, message: Message, target_id: int) -> bool:
    """Make sure the assistant account is inside the target chat.

    A stranger who adds this bot to a group cannot know an
    assistant account is involved, so the bot handles it:
    1. the assistant checks its own membership (see
       _assistant_in_chat for why the bot cannot be asked);
    2. failing that, the assistant joins itself through an
       invite link — a bot CANNOT add anyone to a supergroup
       (Telegram: BOT_METHOD_INVALID on InviteToChannel). The
       group's exported link can be stale (INVITE_HASH_EXPIRED
       in the Railway log, 2026-11-30), so on any join failure a
       fresh link is created and tried once more;
    3. add_chat_members remains as a fallback for basic groups.
    Only when all of that fails does it explain — with the
    assistant's name and profile button — who needs to be added.
    Returns False (after replying) when playback cannot start."""
    me = await _get_assistant_me()
    if me is None:
        return True  # assistant offline: the play path reports that
    assistant = getattr(call, "_assistant", None)
    if assistant is not None:
        if await _assistant_in_chat(assistant, target_id):
            return True
        link = None
        try:
            link = await bot.export_chat_invite_link(target_id)
        except Exception as e:
            log.info("invite link export failed in %s: %s",
                     target_id, e)
        if link and await _try_join(assistant, link, target_id):
            return True
        try:
            created = await bot.create_chat_invite_link(target_id)
            if await _try_join(assistant, created.invite_link,
                               target_id):
                return True
        except Exception as e:
            log.info("invite link create failed in %s: %s",
                     target_id, e)
    try:
        await bot.add_chat_members(target_id, me.id)
        log.info("assistant auto-added to %s", target_id)
        return True
    except Exception as e:
        log.info("assistant auto-add failed in %s: %s", target_id, e)
    text, kb = _assistant_notice(me)
    await message.reply_text(text, reply_markup=kb)
    return False


def _is_peer_error(e: Exception) -> bool:
    """Playback died because the assistant cannot see the chat
    (not a member / kicked) — shown as the add-assistant notice,
    never as a raw Telegram error."""
    s = str(e)
    return "CHANNEL_INVALID" in s or "CHAT_INVALID" in s \
        or "USER_NOT_PARTICIPANT" in s


async def _play_track(client, chat_id: int, track) -> bool:
    url = await music_api.get_stream_url(track)
    st = queues.state(chat_id)
    target = st.channel_id or chat_id
    ok = await call.play_stream(target, url, video=track.video, speed=st.speed)
    if ok:
        queues.start(chat_id, track)
    return ok


_pending_picks: dict[int, tuple[int, bool, list]] = {}


def _exact_families(results, query) -> list:
    """One representative per FAMILY of songs titled exactly what
    was typed, in ranked order.

    Only raw-title matches count: "Kesariya (Dance Mix)" is a
    version of the same song, not a namesake. And listings of the
    same song disagree on credits ("Mithoon, Arijit Singh" vs
    "Arijit Singh") — so candidates whose artist names overlap at
    all are one family, one song. True namesakes (three unrelated
    artists, each with a plain "Snowman") form separate families
    that no ranking can tell apart."""
    raw = query.strip().lower()
    families = []  # [rep_track, set_of_artist_tokens]
    for t in results:
        if _is_cover_version(t.title):
            continue  # a rendition of the song, not another song
        if t.title.strip().lower() != raw:
            continue
        toks = music_api._tokens(t.artist)
        home = None
        for fam in families:
            if toks & fam[1]:
                home = fam
                break
        if home is None:
            families.append([t, set(toks)])
        else:
            home[1] |= toks
            # a candidate can bridge two families — merge them
            for fam in list(families):
                if fam is not home and home[1] & fam[1]:
                    home[1] |= fam[1]
                    families.remove(fam)
    return [fam[0] for fam in families]


def _pick_keyboard(chat_id: int, user_id: int, tracks):
    rows = []
    for i, t in enumerate(tracks):
        label = f"🎵 {t.title} — {t.artist} ({t.duration_str})"
        rows.append([btn(label[:60],
                         callback_data=f"mike:pick:{chat_id}:{user_id}:{i}",
                         style=PRIMARY)])
    rows.append([btn(fx("ᴄᴀɴᴄᴇʟ"),
                     callback_data=f"mike:pickcancel:{chat_id}:{user_id}",
                     style=DANGER)])
    return markup(rows)


async def _play_chosen(bot, message, wait, track, video, force,
                       requester_id):
    """Play or enqueue one chosen track — the shared tail of /play
    and of the pick-a-song buttons."""
    track.requested_by = requester_id
    track.video = video
    chat_id = message.chat.id
    st = queues.state(chat_id)
    if st.playing and not force:
        pos = queues.enqueue(chat_id, track)
        await wait.edit_text(
            fx(f"ǫᴜᴇᴜᴇᴅ ᴀᴛ #{pos}: ") + f"**{track.title}** — {track.artist} "
            f"({track.duration_str})",
            reply_markup=player_keyboard(chat_id))
        return
    try:
        ok = await _play_track(bot, chat_id, track)
    except Exception as e:
        if _is_peer_error(e):
            me = await _get_assistant_me()
            if me is not None:
                text, kb = _assistant_notice(me)
                await wait.edit_text(text, reply_markup=kb)
                return
        await wait.edit_text(fx(f"ᴄᴏᴜʟᴅ ɴᴏᴛ sᴛᴀʀᴛ ᴘʟᴀʏʙᴀᴄᴋ: {e}"))
        return
    if not ok:
        await wait.edit_text(fx(
            "ᴠᴏɪᴄᴇ ᴄʜᴀᴛ sᴛʀᴇᴀᴍɪɴɢ ɪs ɴᴏᴛ ᴀᴠᴀɪʟᴀʙʟᴇ ʀɪɢʜᴛ ɴᴏᴡ "
            "(ᴀssɪsᴛᴀɴᴛ ᴏꜰꜰʟɪɴᴇ). ᴀᴅᴍɪɴ: ᴄʜᴇᴄᴋ STRING_SESSION."))
        return
    if await _send_now_playing(message, track, "ɴᴏᴡ ᴘʟᴀʏɪɴɢ: "):
        try:
            await wait.delete()
        except Exception:
            pass
        return
    await wait.edit_text(
        fx("ɴᴏᴡ ᴘʟᴀʏɪɴɢ: ") + f"**{track.title}** — {track.artist} "
        f"({track.duration_str})",
        reply_markup=player_keyboard(chat_id))


async def _send_now_playing(message: Message, track, prefix: str) -> bool:
    """Send the now-playing card as a photo with the track's thumbnail
    (YouTube thumbnail for YouTube tracks, album art for Saavn ones).
    Returns True when the photo card was sent."""
    if not track.thumbnail:
        return False
    try:
        await message.reply_photo(
            track.thumbnail,
            caption=fx(prefix) + f"**{track.title}** — {track.artist} "
                    f"({track.duration_str})",
            reply_markup=player_keyboard(message.chat.id))
        return True
    except Exception as e:
        log.warning("thumbnail card failed in %s: %s", message.chat.id, e)
        return False


async def on_track_end(chat_id: int):
    """Called by the VC layer when a stream finishes."""
    async with _lock_for(chat_id):
        await _on_track_end_run(chat_id)


async def _on_track_end_run(chat_id: int):
    nxt = queues.next_track(chat_id)
    if nxt is None:
        try:
            await call.stop(chat_id)
        except Exception:
            pass
        return
    try:
        url = await music_api.get_stream_url(nxt)
        st = queues.state(chat_id)
        await call.change_stream(st.channel_id or chat_id, url,
                                 video=nxt.video, speed=st.speed)
    except Exception as e:
        log.warning("track advance failed in %s: %s", chat_id, e)


def register(bot):
    call.set_track_end_callback(on_track_end)

    async def _enqueue_or_play(message: Message, video: bool):
        async with _lock_for(message.chat.id):
            await _enqueue_or_play_run(message, video)

    async def _enqueue_or_play_run(message: Message, video: bool):
        if not await check_force_join(bot, message):
            return
        # Anonymous admins / channel posts have no from_user; 0 keeps
        # requested_by empty instead of crashing on from_user.id.
        uid = message.from_user.id if message.from_user else 0
        query = args_of(message)
        force = query.startswith("-f ")
        if force:
            query = query[3:]
        if query.startswith("-v "):
            video = True
            query = query[3:]
        if not query and message.reply_to_message and (
                message.reply_to_message.audio or message.reply_to_message.voice):
            media = message.reply_to_message.audio or message.reply_to_message.voice
            from ..music_api import Track
            track = Track(id=str(media.file_id),
                          title=(media.title or media.file_name or "audio"),
                          duration=int(media.duration or 0),
                          requested_by=uid, video=video)
            track.stream_url = ""  # telegram files need download; API only build
            await message.reply_text(fx("ʀᴇᴘʟʏ ᴘʟᴀʏ ɪs ꜰᴏʀ ᴀᴘɪ sᴇᴀʀᴄʜ ʀᴇsᴜʟᴛs "
                                        "ɪɴ ᴛʜɪs ʙᴜɪʟᴅ — ɢɪᴠᴇ ᴀ sᴏɴɢ ɴᴀᴍᴇ ᴡɪᴛʜ /play"))
            return
        if not query:
            await message.reply_text(fx("ᴜsᴀɢᴇ: /play <sᴏɴɢ ɴᴀᴍᴇ>"))
            return
        target = queues.state(message.chat.id).channel_id \
            or message.chat.id
        if not await _ensure_assistant(bot, message, target):
            return
        wait = await message.reply_text(fx("sᴇᴀʀᴄʜɪɴɢ…"))
        chat_id = message.chat.id
        st = queues.state(chat_id)
        try:
            pl_tracks = await music_api.playlist(query)
        except Exception as e:
            log.warning("playlist fetch failed for %r: %s", query, e)
            pl_tracks = []
        if pl_tracks:
            for t in pl_tracks:
                t.requested_by = uid
                t.video = video
            if st.playing and not force:
                for t in pl_tracks:
                    queues.enqueue(chat_id, t)
                await wait.edit_text(
                    fx(f"ᴘʟᴀʏʟɪsᴛ ǫᴜᴇᴜᴇᴅ: {len(pl_tracks)} ᴛʀᴀᴄᴋs ᴀᴅᴅᴇᴅ."),
                    reply_markup=player_keyboard(chat_id))
                return
            first, rest = pl_tracks[0], pl_tracks[1:]
            try:
                ok = await _play_track(bot, chat_id, first)
            except Exception as e:
                if _is_peer_error(e):
                    me = await _get_assistant_me()
                    if me is not None:
                        text, kb = _assistant_notice(me)
                        await wait.edit_text(text, reply_markup=kb)
                        return
                await wait.edit_text(fx(f"ᴄᴏᴜʟᴅ ɴᴏᴛ sᴛᴀʀᴛ ᴘʟᴀʏʙᴀᴄᴋ: {e}"))
                return
            if not ok:
                await wait.edit_text(fx(
                    "ᴠᴏɪᴄᴇ ᴄʜᴀᴛ sᴛʀᴇᴀᴍɪɴɢ ɪs ɴᴏᴛ ᴀᴠᴀɪʟᴀʙʟᴇ ʀɪɢʜᴛ ɴᴏᴡ "
                    "(ᴀssɪsᴛᴀɴᴛ ᴏꜰꜰʟɪɴᴇ). ᴀᴅᴍɪɴ: ᴄʜᴇᴄᴋ STRING_SESSION."))
                return
            for t in rest:
                queues.enqueue(chat_id, t)
            note = fx(f"ᴘʟᴀʏʟɪsᴛ: {len(rest)} ᴍᴏʀᴇ ᴛʀᴀᴄᴋs ǫᴜᴇᴜᴇᴅ.")
            if await _send_now_playing(message, first, "ɴᴏᴡ ᴘʟᴀʏɪɴɢ: "):
                try:
                    await wait.delete()
                except Exception:
                    pass
                await message.reply_text(note)
                return
            await wait.edit_text(
                fx("ɴᴏᴡ ᴘʟᴀʏɪɴɢ: ") + f"**{first.title}** — {first.artist} "
                f"({first.duration_str})\n" + note,
                reply_markup=player_keyboard(chat_id))
            return
        try:
            results = await music_api.search(query, limit=5)
        except Exception as e:
            await wait.edit_text(fx(f"ᴍᴜsɪᴄ ᴀᴘɪ ᴇʀʀᴏʀ: {e}"))
            return
        if not results:
            await wait.edit_text(fx("ɴᴏ ʀᴇsᴜʟᴛs ꜰᴏᴜɴᴅ."))
            return
        if not force:
            exact = _exact_families(results, query)
            if len(exact) >= 2:
                # Two or more DIFFERENT songs carry exactly the name
                # typed — no ranking can know which one was meant
                # (the "snowman" trap), so the bot asks instead of
                # guessing. Clear cases never see this.
                picks = exact[:5]
                _pending_picks[chat_id] = (uid, video, picks)
                await wait.edit_text(
                    fx("ɪs ɴᴀᴀᴍ ᴋᴇ ᴋᴀɪ ɢᴀᴀɴᴇ ʜᴀɪɴ — ᴀᴘɴᴀ ᴡᴀʟᴀ ᴄʜᴜɴᴏ:"),
                    reply_markup=_pick_keyboard(chat_id, uid, picks))
                return
        await _play_chosen(bot, message, wait, results[0], video,
                           force, uid)

    @bot.on_message(filters.command("play") & filters.group)
    async def _play(_, message: Message):
        await _enqueue_or_play(message, video=False)

    @bot.on_message(filters.command("vplay") & filters.group)
    async def _vplay(_, message: Message):
        await _enqueue_or_play(message, video=True)

    async def _admin_gate(message: Message) -> bool:
        if not await can_use_music(bot, message):
            await message.reply_text(fx("ᴛʜɪs ᴄᴏᴍᴍᴀɴᴅ ɪs ꜰᴏʀ ɢʀᴏᴜᴘ ᴀᴅᴍɪɴs ᴀɴᴅ ᴀᴜᴛʜ ᴜsᴇʀs ᴏɴʟʏ."))
            return False
        return True

    @bot.on_message(filters.command("pause") & filters.group)
    async def _pause(_, message: Message):
        if await _admin_gate(message) and await call.pause(message.chat.id):
            await message.reply_text(fx("ᴘᴀᴜsᴇᴅ."))
        elif queues.state(message.chat.id).playing:
            await message.reply_text(fx("ᴄᴏᴜʟᴅ ɴᴏᴛ ᴘᴀᴜsᴇ — ᴠᴄ ᴜɴᴀᴠᴀɪʟᴀʙʟᴇ."))

    @bot.on_message(filters.command("resume") & filters.group)
    async def _resume(_, message: Message):
        if await _admin_gate(message) and await call.resume(message.chat.id):
            await message.reply_text(fx("ʀᴇsᴜᴍᴇᴅ."))

    @bot.on_message(filters.command("skip") & filters.group)
    async def _skip(_, message: Message):
        if not await _admin_gate(message):
            return
        async with _lock_for(message.chat.id):
            await _skip_run(message)

    async def _skip_run(message: Message):
        chat_id = message.chat.id
        nxt = queues.next_track(chat_id)
        if nxt is None:
            await call.stop(chat_id)
            await message.reply_text(fx("sᴋɪᴘᴘᴇᴅ. ǫᴜᴇᴜᴇ ɪs ɴᴏᴡ ᴇᴍᴘᴛʏ, ʟᴇᴀᴠɪɴɢ ᴠᴄ."))
            return
        url = await music_api.get_stream_url(nxt)
        st = queues.state(chat_id)
        await call.change_stream(st.channel_id or chat_id, url, video=nxt.video, speed=st.speed)
        if await _send_now_playing(message, nxt, "sᴋɪᴘᴘᴇᴅ. ɴᴏᴡ ᴘʟᴀʏɪɴɢ: "):
            return
        await message.reply_text(fx("sᴋɪᴘᴘᴇᴅ. ɴᴏᴡ ᴘʟᴀʏɪɴɢ: ") + f"**{nxt.title}**",
                                 reply_markup=player_keyboard(chat_id))

    @bot.on_message(filters.command(["stop", "end"]) & filters.group)
    async def _stop(_, message: Message):
        if await _admin_gate(message):
            await call.stop(message.chat.id)
            await message.reply_text(fx("sᴛᴏᴘᴘᴇᴅ ᴀɴᴅ ǫᴜᴇᴜᴇ ᴄʟᴇᴀʀᴇᴅ."))

    @bot.on_message(filters.command("queue") & filters.group)
    async def _queue(_, message: Message):
        st = queues.state(message.chat.id)
        if not st.current and not st.queue:
            await message.reply_text(fx("ǫᴜᴇᴜᴇ ɪs ᴇᴍᴘᴛʏ."))
            return
        lines = []
        if st.current:
            lines.append(fx("ɴᴏᴡ ᴘʟᴀʏɪɴɢ: ") + f"**{st.current.title}** ({st.current.duration_str})")
        for i, t in enumerate(st.queue, 1):
            lines.append(f"{i}. {t.title} ({t.duration_str})")
        await message.reply_text("\n".join(lines),
                                 reply_markup=player_keyboard(message.chat.id))

    @bot.on_message(filters.command("player") & filters.group)
    async def _player(_, message: Message):
        st = queues.state(message.chat.id)
        if not st.current:
            await message.reply_text(fx("ɴᴏᴛʜɪɴɢ ɪs ᴘʟᴀʏɪɴɢ."))
            return
        state = fx("ᴘᴀᴜsᴇᴅ") if st.paused else fx("ᴘʟᴀʏɪɴɢ")
        await message.reply_text(
            f"**{st.current.title}** — {st.current.artist}\n"
            + fx(f"sᴛᴀᴛᴜs: ") + state + fx(f" • sᴘᴇᴇᴅ: {st.speed}x • "
            f"ʟᴏᴏᴘ: {st.loop} • ǫᴜᴇᴜᴇ: {len(st.queue)} ᴛʀᴀᴄᴋs"),
            reply_markup=player_keyboard(message.chat.id))

    @bot.on_message(filters.command("shuffle") & filters.group)
    async def _shuffle(_, message: Message):
        if await _admin_gate(message):
            n = queues.shuffle(message.chat.id)
            await message.reply_text(fx(f"sʜᴜꜰꜰʟᴇᴅ {n} ǫᴜᴇᴜᴇᴅ ᴛʀᴀᴄᴋs."))

    @bot.on_message(filters.command("loop") & filters.group)
    async def _loop(_, message: Message):
        if not await _admin_gate(message):
            return
        arg = args_of(message).strip().lower()
        st = queues.state(message.chat.id)
        if arg in ("off", "0"):
            st.loop = 0
        elif arg in ("song", "1", "current"):
            st.loop = 1
        elif arg in ("queue", "2"):
            st.loop = 2
        else:
            st.loop = (st.loop + 1) % 3
        label = {0: "ᴏꜰꜰ", 1: "ᴄᴜʀʀᴇɴᴛ sᴏɴɢ", 2: "ᴡʜᴏʟᴇ ǫᴜᴇᴜᴇ"}[st.loop]
        await message.reply_text(fx("ʟᴏᴏᴘ: ") + label)

    async def _seek(message: Message, sign: int):
        if not await _admin_gate(message):
            return
        st = queues.state(message.chat.id)
        if not st.current:
            await message.reply_text(fx("ɴᴏᴛʜɪɴɢ ɪs ᴘʟᴀʏɪɴɢ."))
            return
        try:
            secs = int(args_of(message) or 10)
        except ValueError:
            secs = 10
        st.position = max(0, st.position + sign * secs)
        url = await music_api.get_stream_url(st.current)
        await call.change_stream(st.channel_id or message.chat.id, url,
                                 video=st.current.video, seek=st.position,
                                 speed=st.speed)
        await message.reply_text(fx(f"sᴇᴇᴋᴇᴅ ᴛᴏ {st.position}s."))

    @bot.on_message(filters.command("seek") & filters.group)
    async def _seek_fwd(_, message: Message):
        await _seek(message, +1)

    @bot.on_message(filters.command("seekback") & filters.group)
    async def _seek_back(_, message: Message):
        await _seek(message, -1)

    @bot.on_message(filters.command("speed") & filters.group)
    async def _speed(_, message: Message):
        if not await _admin_gate(message):
            return
        st = queues.state(message.chat.id)
        try:
            val = float(args_of(message) or 0)
        except ValueError:
            val = 0
        if not (0.5 <= val <= 2.0):
            await message.reply_text(fx(f"ᴄᴜʀʀᴇɴᴛ sᴘᴇᴇᴅ: {st.speed}x. "
                                        "ᴜsᴀɢᴇ: /speed 0.5–2.0"))
            return
        st.speed = val
        if st.current:
            url = await music_api.get_stream_url(st.current)
            await call.change_stream(st.channel_id or message.chat.id, url,
                                     video=st.current.video, speed=val)
        await message.reply_text(fx(f"sᴘᴇᴇᴅ sᴇᴛ ᴛᴏ {val}x."))

    @bot.on_message(filters.command("playmode") & filters.group)
    async def _playmode(_, message: Message):
        mode = args_of(message).strip().lower()
        if mode in ("direct", "inline"):
            await db.set_playmode(message.chat.id, mode)
            await message.reply_text(fx(f"ᴘʟᴀʏᴍᴏᴅᴇ sᴇᴛ ᴛᴏ {mode}."))
        else:
            cur = await db.get_playmode(message.chat.id)
            await message.reply_text(fx(f"ᴘʟᴀʏᴍᴏᴅᴇ: {cur}. ᴜsᴀɢᴇ: /playmode ᴅɪʀᴇᴄᴛ|ɪɴʟɪɴᴇ"))

    @bot.on_message(filters.command("channelplay") & filters.group)
    async def _channelplay(_, message: Message):
        if not await _admin_gate(message):
            return
        arg = args_of(message).strip()
        st = queues.state(message.chat.id)
        if arg.lower() in ("off", "disable"):
            st.channel_id = None
            await message.reply_text(fx("ᴄʜᴀɴɴᴇʟ ᴘʟᴀʏ ᴏꜰꜰ."))
            return
        try:
            chat = await bot.get_chat(arg if arg else message.chat.id)
            st.channel_id = chat.id
            await message.reply_text(fx(f"ᴄʜᴀɴɴᴇʟ ᴘʟᴀʏ ᴏɴ ꜰᴏʀ: {chat.title}"))
        except Exception as e:
            await message.reply_text(fx(f"ᴄᴏᴜʟᴅ ɴᴏᴛ sᴇᴛ ᴄʜᴀɴɴᴇʟ: {e}"))

    # -- player buttons ---------------------------------------------------------
    @bot.on_callback_query(filters.regex(r"^mike:(pause|resume|skip|stop):"))
    async def _buttons(_, query):
        async with _lock_for(int(query.data.split(":")[2])):
            await _buttons_run(query)

    async def _buttons_run(query):
        action, chat_id = query.data.split(":")[1], int(query.data.split(":")[2])
        if query.message and query.message.chat.id != chat_id:
            chat_id = query.message.chat.id
        if action == "pause":
            if not await call.pause(chat_id):
                # Stale card: the call is over, clear the dead queue
                # state and say so instead of claiming it paused.
                await call.stop(chat_id)
                await query.answer(fx("nothing is playing right now."),
                                   show_alert=True)
                return
            text = fx("ᴘᴀᴜsᴇᴅ.")
        elif action == "resume":
            if not await call.resume(chat_id):
                await call.stop(chat_id)
                await query.answer(fx("nothing is playing right now."),
                                   show_alert=True)
                return
            text = fx("ʀᴇsᴜᴍᴇᴅ.")
        elif action == "stop":
            await call.stop(chat_id)
            text = fx("sᴛᴏᴘᴘᴇᴅ.")
        else:  # skip
            nxt = queues.next_track(chat_id)
            if nxt is None:
                await call.stop(chat_id)
                text = fx("sᴋɪᴘᴘᴇᴅ. ǫᴜᴇᴜᴇ ᴇᴍᴘᴛʏ.")
            else:
                url = await music_api.get_stream_url(nxt)
                st = queues.state(chat_id)
                await call.change_stream(st.channel_id or chat_id, url,
                                         video=nxt.video, speed=st.speed)
                text = fx("ɴᴏᴡ ᴘʟᴀʏɪɴɢ: ") + nxt.title
        await query.answer(text)

    # -- pick-a-song buttons ------------------------------------------------------
    @bot.on_callback_query(filters.regex(r"^mike:pickcancel:"))
    async def _pick_cancel(_, query):
        parts = query.data.split(":")
        chat_id, user_id = int(parts[2]), int(parts[3])
        if query.from_user.id != user_id:
            await query.answer(
                fx("ʏᴇ ᴄʜᴏɪᴄᴇ ᴜsᴋɪ ʜᴀɪ ᴊɪsɴᴇ sᴇᴀʀᴄʜ ᴋɪʏᴀ ᴛʜᴀ."),
                show_alert=True)
            return
        _pending_picks.pop(chat_id, None)
        try:
            await query.message.delete()
        except Exception:
            pass
        await query.answer(fx("ᴄᴀɴᴄᴇʟʟᴇᴅ."))

    @bot.on_callback_query(filters.regex(r"^mike:pick:"))
    async def _pick(_, query):
        parts = query.data.split(":")
        chat_id = int(parts[2])
        user_id = int(parts[3])
        idx = int(parts[4])
        if query.from_user.id != user_id:
            await query.answer(
                fx("ʏᴇ ᴄʜᴏɪᴄᴇ ᴜsᴋɪ ʜᴀɪ ᴊɪsɴᴇ sᴇᴀʀᴄʜ ᴋɪʏᴀ ᴛʜᴀ."),
                show_alert=True)
            return
        pending = _pending_picks.pop(chat_id, None)
        if (not pending or pending[0] != user_id
                or idx >= len(pending[2])):
            await query.answer(
                fx("ʏᴇ ᴄʜᴏɪᴄᴇ ᴇxᴘɪʀᴇ ʜᴏ ɢᴀʏɪ — ᴘʜɪʀ sᴇ /play ᴋᴀʀᴏ."),
                show_alert=True)
            return
        _, video, picks = pending
        await query.answer()
        async with _lock_for(chat_id):
            await _play_chosen(bot, query.message, query.message,
                               picks[idx], video, False, user_id)
