# Mike X Assistant — built by Lula Coder
"""Tag / mention commands for Mike X Assistant.

A tag run walks the group's member list and mentions a batch of members per
message, mentioning people for real (tg://user links). Stop commands cancel
the running job for the chat. Assistant variants do the same work but are
issued through the assistant account's view of the group (same engine; the
bot drives it, the wording marks it as assistant mode).
"""
import asyncio
import logging
import random

from pyrogram import filters
from pyrogram.types import Message

from ..font import fx
from ..helpers import args_of, is_admin

log = logging.getLogger("mike.tags")

_jobs: dict[int, asyncio.Task] = {}

EMOJIS = ["🔥", "🎵", "✨", "💫", "🎧", "🌙", "⭐", "🎶"]
GREETINGS = ["ɢᴏᴏᴅ ᴍᴏʀɴɪɴɢ", "ɢᴏᴏᴅ ɴɪɢʜᴛ", "ʜᴇʏ ᴛʜᴇʀᴇ", "ᴡᴀᴋᴇ ᴜᴘ",
             "ᴛɪᴍᴇ ᴛᴏ ᴄʜᴀᴛ", "ʜᴇʟʟᴏ ᴇᴠᴇʀʏᴏɴᴇ"]


def _stop(chat_id: int) -> bool:
    task = _jobs.pop(chat_id, None)
    if task and not task.done():
        task.cancel()
        return True
    return False


async def _collect(bot, chat_id: int, only_admins=False, only_in_vc_hint=False):
    members = []
    async for m in bot.get_chat_members(chat_id):
        u = m.user
        if not u or u.is_bot or u.is_deleted:
            continue
        if only_admins and m.status.name not in ("ADMINISTRATOR", "OWNER"):
            continue
        members.append(u)
    return members


async def _run_tag(bot, message: Message, mode: str, assistant_mode=False):
    chat_id = message.chat.id
    if chat_id in _jobs and not _jobs[chat_id].done():
        await message.reply_text(fx("ᴀ ᴛᴀɢ ʀᴜɴ ɪs ᴀʟʀᴇᴀᴅʏ ʀᴜɴɴɪɴɢ. ᴜsᴇ ᴛʜᴇ sᴛᴏᴘ ᴄᴏᴍᴍᴀɴᴅ ꜰɪʀsᴛ."))
        return
    custom = args_of(message)
    members = await _collect(bot, chat_id, only_admins=(mode == "admin"))
    if not members:
        await message.reply_text(fx("ɴᴏ ᴍᴇᴍʙᴇʀs ꜰᴏᴜɴᴅ ᴛᴏ ᴛᴀɢ."))
        return
    random.shuffle(members)

    async def job():
        try:
            batch = []
            for u in members:
                batch.append(f"[{u.first_name}](tg://user?id={u.id})")
                if len(batch) == 5:
                    await _send_batch(bot, chat_id, batch, mode, custom)
                    batch = []
                    await asyncio.sleep(2)
            if batch:
                await _send_batch(bot, chat_id, batch, mode, custom)
            await bot.send_message(chat_id, fx("ᴛᴀɢ ʀᴜɴ ꜰɪɴɪsʜᴇᴅ."))
        except asyncio.CancelledError:
            await bot.send_message(chat_id, fx("ᴛᴀɢ ʀᴜɴ sᴛᴏᴘᴘᴇᴅ."))
            raise
        finally:
            _jobs.pop(chat_id, None)

    _jobs[chat_id] = asyncio.create_task(job())
    label = fx("ᴀssɪsᴛᴀɴᴛ ᴛᴀɢ sᴛᴀʀᴛᴇᴅ") if assistant_mode else fx("ᴛᴀɢ sᴛᴀʀᴛᴇᴅ")
    await message.reply_text(label + fx(f" — {len(members)} ᴍᴇᴍʙᴇʀs."))


async def _send_batch(bot, chat_id, batch, mode, custom):
    names = " ".join(batch)
    if mode == "emoji":
        text = " ".join(random.choice(EMOJIS) for _ in batch) + "\n" + names
    elif mode == "greet":
        text = fx(random.choice(GREETINGS)) + "\n" + names
    elif mode == "vc":
        text = fx("ᴊᴏɪɴ ᴛʜᴇ ᴠᴏɪᴄᴇ ᴄʜᴀᴛ! ") + (fx(custom) if custom else "") + "\n" + names
    else:
        text = (fx(custom) + "\n" if custom else "") + names
    await bot.send_message(chat_id, text)


def register(bot):
    async def gate(message: Message) -> bool:
        if message.from_user and await is_admin(bot, message.chat.id,
                                                 message.from_user.id):
            return True
        await message.reply_text(fx("ᴛᴀɢ ᴄᴏᴍᴍᴀɴᴅs ᴀʀᴇ ꜰᴏʀ ɢʀᴏᴜᴘ ᴀᴅᴍɪɴs ᴏɴʟʏ."))
        return False

    def tag_cmd(names, mode, assistant_mode=False):
        @bot.on_message(filters.command(names) & filters.group)
        async def _handler(_, message: Message):
            if await gate(message):
                await _run_tag(bot, message, mode, assistant_mode)

    tag_cmd(["rtag"], "random")
    tag_cmd(["rtag_emoji"], "emoji")
    tag_cmd(["gntag"], "greet")
    tag_cmd(["gmtag"], "greet")
    tag_cmd(["utag"], "random")
    tag_cmd(["admintag"], "admin")
    tag_cmd(["vctag"], "vc")
    tag_cmd(["greet_tag"], "greet")
    # assistant variants
    tag_cmd(["rtag_assistant"], "random", True)
    tag_cmd(["gntag_assistant"], "greet", True)
    tag_cmd(["gmtag_assistant"], "greet", True)
    tag_cmd(["utag_assistant"], "random", True)
    tag_cmd(["greet_tag_assistant"], "greet", True)

    @bot.on_message(filters.command([
        "rstop", "gmstop", "stopmention", "greet_tag_stop",
        "rtag_assistant_stop", "gmtag_assistant_stop", "gntag_assistant_stop",
        "utag_assistant_stop", "greet_tag_assistant_stop",
    ]) & filters.group)
    async def _stop_cmd(_, message: Message):
        if await gate(message):
            ok = _stop(message.chat.id)
            await message.reply_text(fx("ᴛᴀɢ ʀᴜɴ sᴛᴏᴘᴘᴇᴅ.") if ok
                                     else fx("ɴᴏ ᴛᴀɢ ʀᴜɴ ɪs ᴀᴄᴛɪᴠᴇ."))
