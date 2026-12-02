# Mike X Assistant — built by Lula Coder
"""Bot statistics commands for Mike X Assistant.

/stats        — totals: groups the bot is in, how many of them it is
                admin in, and how many users talk to it in DM.
/stats_group  — (owner/sudo only) every group, with its invite link.
/stats_user   — (owner/sudo only) every DM user, with a profile link.

Group admin status and invite links are checked LIVE against Telegram
on every call, so the lists always reflect the present, not the day
the chat was first noted in the database.
"""
import logging

from pyrogram import filters
from pyrogram.enums import ChatMemberStatus
from pyrogram.types import Message

from .. import db
from ..font import fx

log = logging.getLogger("mike.stats")

_ADMIN_STATUSES = (ChatMemberStatus.ADMINISTRATOR, ChatMemberStatus.OWNER)
_CHUNK = 3800  # stay safely under Telegram's 4096-char message limit


def _clean(text: str) -> str:
    """Make a title/name safe to put inside a markdown link label."""
    return (text or "").replace("[", "").replace("]", "").strip() or "—"


async def _group_rows(bot) -> list[dict]:
    """Live-check every noted chat; drop ones the bot is no longer in."""
    me = await bot.get_me()
    rows = []
    for doc in await db.all_chat_docs():
        chat_id = doc["_id"]
        try:
            member = await bot.get_chat_member(chat_id, me.id)
        except Exception:
            continue  # bot was removed / chat is gone
        title = doc.get("title") or ""
        link = ""
        try:
            chat = await bot.get_chat(chat_id)
            title = chat.title or title
            if chat.username:
                link = f"https://t.me/{chat.username}"
            elif chat.invite_link:
                link = chat.invite_link
        except Exception:
            pass
        is_admin = member.status in _ADMIN_STATUSES
        if not link and is_admin:
            try:
                link = await bot.export_chat_invite_link(chat_id)
            except Exception:
                link = ""
        rows.append({"id": chat_id, "title": title,
                     "admin": is_admin, "link": link})
    return rows


async def _send_chunked(message: Message, header: str, lines: list[str]):
    """Send header + lines, splitting into as many messages as needed."""
    buf, first = header, True
    for line in lines:
        if len(buf) + len(line) + 1 > _CHUNK:
            await message.reply_text(buf)
            buf, first = "", False
        buf += ("\n" if buf else "") + line
    if buf:
        await message.reply_text(buf)


def register(bot):
    @bot.on_message(filters.command("stats"))
    async def _stats(_, message: Message):
        if not (message.from_user and await db.is_sudo(message.from_user.id)):
            await message.reply_text(fx("this command is only for the owner."))
            return
        m = await message.reply_text(fx("checking stats…"))
        rows = await _group_rows(bot)
        dm_users = await db.all_dm_user_docs()
        users = await db.all_users()
        admin_count = sum(1 for r in rows if r["admin"])
        text = (fx("mike x assistant — stats\n")
                + fx(f"groups i am in: {len(rows)}\n")
                + fx(f"groups where i am admin: {admin_count}\n")
                + fx(f"users in dm: {len(dm_users)}\n")
                + fx(f"total users seen: {len(users)}"))
        await m.edit_text(text)

    @bot.on_message(filters.command("stats_group"))
    async def _stats_group(_, message: Message):
        if not (message.from_user and await db.is_sudo(message.from_user.id)):
            await message.reply_text(fx("this command is only for the owner."))
            return
        m = await message.reply_text(fx("fetching group list…"))
        rows = await _group_rows(bot)
        await m.delete()
        if not rows:
            await message.reply_text(fx("i am not in any group yet."))
            return
        admin_count = sum(1 for r in rows if r["admin"])
        header = fx(f"groups ({len(rows)}) — admin in {admin_count}:")
        lines = []
        for i, r in enumerate(rows, 1):
            title = _clean(r["title"]) or str(r["id"])
            tag = fx(" (admin)") if r["admin"] else ""
            if r["link"]:
                lines.append(f"{i}. [{fx(title)}]({r['link']}){tag}")
            else:
                lines.append(f"{i}. {fx(title)}{tag} — " + fx("no invite link"))
        await _send_chunked(message, header, lines)

    @bot.on_message(filters.command("stats_user"))
    async def _stats_user(_, message: Message):
        if not (message.from_user and await db.is_sudo(message.from_user.id)):
            await message.reply_text(fx("this command is only for the owner."))
            return
        docs = await db.all_dm_user_docs()
        if not docs:
            await message.reply_text(fx("no dm users yet."))
            return
        header = fx(f"dm users ({len(docs)}):")
        lines = []
        for i, d in enumerate(docs, 1):
            name = _clean(d.get("name") or "user")
            line = f"{i}. [{fx(name)}](tg://user?id={d['_id']})"
            if d.get("username"):
                line += f" — @{d['username']}"
            lines.append(line)
        await _send_chunked(message, header, lines)
