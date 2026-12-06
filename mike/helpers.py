# Mike X Assistant — built by Lula Coder
"""Shared handler helpers: force-join, permissions, target parsing."""
import logging

from pyrogram.enums import ChatMemberStatus
from pyrogram.types import Message

from . import config, db
from .commands import ALL_COMMANDS
from .font import fx
from .keyboards import PRIMARY, SUCCESS, btn, markup

log = logging.getLogger("mike.helpers")

# Every command name the force-join gate applies to: the canonical
# registry (menu + help-only) plus handler aliases that live only
# in a filters.command list.
_KNOWN_COMMANDS = frozenset(ALL_COMMANDS) | {"sticker"}

_ADMIN_STATUSES = (ChatMemberStatus.ADMINISTRATOR, ChatMemberStatus.OWNER)


async def is_admin(client, chat_id: int, user_id: int) -> bool:
    if user_id in config.SUDO_USERS or await db.is_sudo(user_id):
        return True
    try:
        m = await client.get_chat_member(chat_id, user_id)
        return m.status in _ADMIN_STATUSES
    except Exception:
        return False


async def can_use_music(client, message: Message) -> bool:
    """Music admin gate: group admin, auth user, or sudo."""
    chat_id = message.chat.id
    user = message.from_user
    if user is None:
        # Anonymous admin or a post sent as a channel: there is no user
        # to check, and reading from_user.id here crashed the player
        # controls (live traceback, 2026-12-06). An anonymous group
        # admin posts AS the group itself, so sender_chat == this chat
        # means an admin sent it — allow. Anything else (a linked
        # channel post) is denied quietly instead of crashing.
        sender = message.sender_chat
        return sender is not None and sender.id == chat_id
    user_id = user.id
    if await is_admin(client, chat_id, user_id):
        return True
    return user_id in await db.auth_list(chat_id)


import time

_member_cache: dict[int, float] = {}
_MEMBER_TTL = 300  # seconds; only positive results are cached


async def channel_member(client, user_id: int, fresh: bool = False) -> bool:
    """True if the user is in the force-join channel. Joined results
    are cached briefly so the global gate does not query Telegram for
    every command; a not-joined result is never cached, so joining
    and retrying works at once. fresh=True (the Try Again button)
    always asks Telegram again."""
    now = time.monotonic()
    if not fresh and _member_cache.get(user_id, 0) > now:
        return True
    m = await client.get_chat_member(f"@{config.FORCE_JOIN_CHANNEL}", user_id)
    if m.status in (ChatMemberStatus.LEFT, ChatMemberStatus.BANNED):
        return False
    _member_cache[user_id] = now + _MEMBER_TTL
    return True


async def force_join_gate(client, message: Message) -> bool:
    """Global force-join gate for EVERY command, groups and private.

    True means the command may run. When the user has not joined the
    channel, this sends the join prompt WITH a signature photo and
    returns False so the caller can stop the command from running.
    Sudo users and other bots are never gated (bots cannot join).

    Only Mike's OWN commands are gated. The gate handler fires on
    any "/..." text, including commands that do not exist here
    ("/a") or are aimed at another bot ("/play@otherbot") —
    demanding a channel join for those is wrong, so they pass
    through untouched; no handler of ours would match them anyway.
    """
    text = (message.text or "").lstrip()
    if not text.startswith("/"):
        return True
    head = text.split(None, 1)[0][1:]
    name, _, target = head.partition("@")
    if name.lower() not in _KNOWN_COMMANDS:
        return True
    if target:
        me = getattr(client, "me", None)
        if me is not None and me.username \
                and target.lower() != me.username.lower():
            return True
    user = message.from_user
    if user is None or user.is_bot:
        return True
    if user.id in config.SUDO_USERS or await db.is_sudo(user.id):
        return True
    try:
        if await channel_member(client, user.id):
            return True
    except Exception as e:
        log.warning("force-join check failed for %s: %s", user.id, e)
    if message.chat.type.value == "private":
        # Still note DM users so broadcasts can reach them later.
        try:
            await db.note_user(user.id, user.first_name or "")
        except Exception:
            pass
    kb = markup([
        [btn(fx("ᴊᴏɪɴ ᴏᴜʀ ᴄʜᴀɴɴᴇʟ"), url=config.FORCE_JOIN_URL,
             style=PRIMARY)],
        [btn(fx("ᴛʀʏ ᴀɢᴀɪɴ"), callback_data="forcejoin:check",
             style=SUCCESS)],
    ])
    text = fx("ᴛᴏ ᴜsᴇ ᴍɪᴋᴇ x ᴀssɪsᴛᴀɴᴛ, ᴊᴏɪɴ ᴏᴜʀ ᴍᴀɪɴ ᴄʜᴀɴɴᴇʟ "
              "ꜰɪʀsᴛ, ᴛʜᴇɴ ᴛʀʏ ᴀɢᴀɪɴ.")
    try:
        from .photos import next_photo

        photo = next_photo()
        if photo:
            await message.reply_photo(photo, caption=text, reply_markup=kb)
            return False
    except Exception as e:
        log.warning("force-join photo prompt failed: %s", e)
    try:
        await message.reply_text(text, reply_markup=kb)
    except Exception:
        pass
    return False


async def check_force_join(client, message: Message) -> bool:
    """True if the user may use the bot. Replies with a join prompt if not."""
    user = message.from_user
    if user is None or user.id in config.SUDO_USERS:
        return True
    if message.chat.type.value == "private":
        return True
    try:
        m = await client.get_chat_member(f"@{config.FORCE_JOIN_CHANNEL}", user.id)
        if m.status in (ChatMemberStatus.LEFT, ChatMemberStatus.BANNED):
            raise ValueError("not joined")
        return True
    except Exception:
        kb = markup([
            [btn(fx("ᴊᴏɪɴ ᴏᴜʀ ᴄʜᴀɴɴᴇʟ"), url=config.FORCE_JOIN_URL,
                 style=PRIMARY)],
            [btn(fx("ᴛʀʏ ᴀɢᴀɪɴ"), callback_data="forcejoin:check",
                 style=SUCCESS)],
        ])
        await message.reply_text(
            fx("ᴛᴏ ᴜsᴇ ᴍɪᴋᴇ x ᴀssɪsᴛᴀɴᴛ ɪɴ ᴛʜɪs ɢʀᴏᴜᴘ, ᴊᴏɪɴ ᴏᴜʀ ᴍᴀɪɴ "
               "ᴄʜᴀɴɴᴇʟ ꜰɪʀsᴛ, ᴛʜᴇɴ ᴛʀʏ ᴀɢᴀɪɴ."),
            reply_markup=kb)
        return False


def target_user(message: Message):
    """Resolve the user a command acts on: reply target or @username/id arg."""
    if message.reply_to_message and message.reply_to_message.from_user:
        return message.reply_to_message.from_user
    parts = (message.text or "").split()
    if len(parts) > 1:
        return parts[1]  # username or numeric id, resolved by caller
    return None


async def resolve_target(client, message: Message):
    """Return a pyrogram User for reply/@username/id, or None."""
    t = target_user(message)
    if t is None:
        return None
    if hasattr(t, "id"):
        return t
    try:
        return await client.get_users(t)
    except Exception:
        return None


def args_of(message: Message) -> str:
    parts = (message.text or "").split(None, 1)
    return parts[1] if len(parts) > 1 else ""


def mention(user) -> str:
    if user is None:
        return fx("ᴜsᴇʀ")
    name = getattr(user, "first_name", None) or "user"
    return f"[{name}](tg://user?id={user.id})"
