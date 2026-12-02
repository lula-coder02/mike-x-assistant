# Mike X Assistant — built by Lula Coder
"""DM notices for group-only commands.

Music and moderation commands only work inside groups. Used in the
bot's DM they used to get complete silence — now the bot answers
with a short note and an add-to-group button. This module is
registered LAST, so any command that genuinely works in DM keeps
working: its own handler runs first and this one never sees it.
"""
import logging

from pyrogram import filters
from pyrogram.types import Message

from .. import config
from ..font import fx
from ..keyboards import PRIMARY, btn, markup

log = logging.getLogger("mike.dmnotice")

MUSIC_CMDS = ["play", "vplay", "pause", "resume", "skip", "stop",
              "queue", "player", "shuffle", "loop", "seek", "seekback",
              "speed", "playmode", "channelplay"]
ADMIN_CMDS = ["ban", "unban", "kick", "mute", "unmute", "promote",
              "demote", "del", "purge", "zombies", "adminlist",
              "owner", "report", "welcome", "setwelcome"]


def _cmd_of(message: Message) -> str:
    return (message.text or "").split()[0].split("@")[0]


def _add_kb(bot):
    uname = bot.me.username if bot.me else config.BOT_USERNAME
    return markup([[btn(fx("add me to a group"),
                        url=f"https://t.me/{uname}?startgroup=true",
                        style=PRIMARY)]])


def register(bot):
    @bot.on_message(filters.private & filters.command(MUSIC_CMDS))
    async def _music_dm(_, message: Message):
        await message.reply_text(
            fx("music only works in groups, not in dm. add me to a "
               "group, then use ")
            + f"<code>{_cmd_of(message)}</code>"
            + fx(" there — i will join the voice chat and play."),
            reply_markup=_add_kb(bot))

    @bot.on_message(filters.private & filters.command(ADMIN_CMDS))
    async def _admin_dm(_, message: Message):
        await message.reply_text(
            fx("this is a group command — it does not work in dm. "
               "use ")
            + f"<code>{_cmd_of(message)}</code>"
            + fx(" in a group where i am an admin."),
            reply_markup=_add_kb(bot))
