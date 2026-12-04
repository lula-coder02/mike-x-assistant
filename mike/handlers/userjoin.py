# Mike X Assistant — built by Lula Coder
"""Main-channel join tracking + /user_join for Mike X Assistant.

Telegram never hands a bot the full historical subscriber list of a
channel, so the bot tracks joins itself: every chat-member update from
the force-join channel (@Anime_Shit_main) is recorded in the database
from the moment this module runs (the bot must be an admin in the
channel for Telegram to send those updates). A user who leaves is
removed again, so the tracked list stays current.

/user_join (owner/sudo only) shows the channel's live subscriber total
plus how many joins the bot has tracked, and the List button under it
pages through the tracked users.
"""
import logging
from datetime import datetime, timedelta, timezone

from pyrogram import filters
from pyrogram.enums import ChatMemberStatus
from pyrogram.types import CallbackQuery, ChatMemberUpdated, Message

from .. import config, db
from ..font import fx
from ..keyboards import PRIMARY, SUCCESS, btn, markup

log = logging.getLogger("mike.userjoin")

_PAGE = 10
_IST = timezone(timedelta(hours=5, minutes=30))
_GONE = (ChatMemberStatus.LEFT, ChatMemberStatus.BANNED)


def _clean(text: str) -> str:
    """Make a title/name safe to put inside a markdown link label."""
    return (text or "").replace("[", "").replace("]", "").strip() or "—"


def _is_main_channel(chat) -> bool:
    if chat is None:
        return False
    username = (getattr(chat, "username", None) or "").lower()
    return username == config.FORCE_JOIN_CHANNEL.lower()


async def _summary(bot):
    """(text, keyboard) for the /user_join home screen."""
    docs = await db.chan_join_docs()
    total = None
    title = f"@{config.FORCE_JOIN_CHANNEL}"
    try:
        chat = await bot.get_chat(f"@{config.FORCE_JOIN_CHANNEL}")
        title = chat.title or title
        total = getattr(chat, "members_count", None)
    except Exception as e:  # bot not in the channel / Telegram hiccup
        log.warning("get_chat for main channel failed: %s", e)
    lines = [fx("main channel — ") + f"**{fx(_clean(title))}**", ""]
    if total is not None:
        lines.append(fx(f"total subscribers: {total}"))
    else:
        lines.append(fx("total subscribers: n/a (make me admin in the "
                        "channel to see the live total)"))
    lines.append(fx(f"joins tracked by me: {len(docs)}"))
    kb = markup([
        [btn(fx("list"), callback_data="uj:list:0", style=PRIMARY),
         btn(fx("channel"), url=config.FORCE_JOIN_URL, style=SUCCESS)],
    ])
    return "\n".join(lines), kb


def _list_page(docs: list[dict], page: int):
    """(text, page, total_pages) for one page of the tracked list."""
    total_pages = max(1, (len(docs) + _PAGE - 1) // _PAGE)
    page = min(max(page, 0), total_pages - 1)
    chunk = docs[page * _PAGE:(page + 1) * _PAGE]
    lines = [fx(f"joined users ({len(docs)}) — page "
                f"{page + 1}/{total_pages}"), ""]
    for i, d in enumerate(chunk, page * _PAGE + 1):
        name = _clean(d.get("name") or "user")
        line = f"{i}. [{fx(name)}](tg://user?id={d['_id']})"
        if d.get("username"):
            line += f" — @{d['username']}"
        if d.get("joined_at"):
            day = datetime.fromtimestamp(d["joined_at"], _IST)
            line += fx(f" — joined {day.strftime('%d %b %Y')}")
        lines.append(line)
    return "\n".join(lines), page, total_pages


def register(bot):
    @bot.on_chat_member_updated()
    async def _track(_, update: ChatMemberUpdated):
        if not _is_main_channel(update.chat):
            return
        old, new = update.old_chat_member, update.new_chat_member
        member = new or old
        user = member.user if member else None
        if user is None or user.is_bot:
            return
        old_status = old.status if old else ChatMemberStatus.LEFT
        new_status = new.status if new else ChatMemberStatus.LEFT
        if old_status in _GONE and new_status == ChatMemberStatus.MEMBER:
            await db.chan_join_add(user.id, user.first_name or "",
                                   user.username or "")
        elif new_status in _GONE and old_status not in _GONE:
            await db.chan_join_remove(user.id)

    @bot.on_message(filters.command("user_join"))
    async def _user_join(_, message: Message):
        if not (message.from_user and await db.is_sudo(message.from_user.id)):
            await message.reply_text(fx("this command is only for the owner."))
            return
        text, kb = await _summary(bot)
        await message.reply_text(text, reply_markup=kb)

    @bot.on_callback_query(filters.regex(r"^uj:(list:\d+|home)$"))
    async def _cb(_, query: CallbackQuery):
        if not (query.from_user and await db.is_sudo(query.from_user.id)):
            await query.answer(fx("owner only."), show_alert=True)
            return
        if query.data == "uj:home":
            text, kb = await _summary(bot)
            await query.message.edit_text(text, reply_markup=kb)
            await query.answer()
            return
        docs = await db.chan_join_docs()
        if not docs:
            await query.answer(fx("no joins tracked yet."), show_alert=True)
            return
        page = int(query.data.split(":")[2])
        text, page, total_pages = _list_page(docs, page)
        nav = []
        if page > 0:
            nav.append(btn(fx("prev"), callback_data=f"uj:list:{page - 1}"))
        if page < total_pages - 1:
            nav.append(btn(fx("next"), callback_data=f"uj:list:{page + 1}"))
        rows = [nav] if nav else []
        rows.append([btn(fx("back"), callback_data="uj:home", style=PRIMARY)])
        await query.message.edit_text(text, reply_markup=markup(rows))
        await query.answer()
