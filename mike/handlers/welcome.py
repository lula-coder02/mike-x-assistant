# Mike X Assistant — built by Lula Coder
"""Welcome / goodbye screens for Mike X Assistant."""
from pyrogram import filters
from pyrogram.enums import ChatMemberStatus
from pyrogram.types import ChatMemberUpdated, Message

from .. import config, db
from ..font import fx
from ..keyboards import PRIMARY, SUCCESS, btn, markup
from ..photos import next_photo

DEFAULT_WELCOME = ("ᴡᴇʟᴄᴏᴍᴇ {mention} ᴛᴏ **{group}**!\n"
                   "ɢʟᴀᴅ ᴛᴏ sᴇᴇ ʏᴏᴜ ʜᴇʀᴇ. ᴘʟᴇᴀsᴇ ʙᴇ ᴋɪɴᴅ, ɴᴏ sᴘᴀᴍ, "
                   "ᴀɴᴅ ᴇɴᴊᴏʏ ᴛʜᴇ ᴍᴜsɪᴄ.\n"
                   "ᴜsᴇ /help ᴛᴏ sᴇᴇ ᴡʜᴀᴛ ɪ ᴄᴀɴ ᴅᴏ.")


async def _welcome_enabled(chat_id: int) -> bool:
    doc = await db.kv_get("greet", chat_id)
    return bool(doc.get("enabled", True)) if doc else True


async def _welcome_text(chat_id: int) -> str:
    doc = await db.kv_get("greet", chat_id)
    return (doc or {}).get("text") or DEFAULT_WELCOME


def _kb(bot_username: str):
    return markup([
        [btn(fx("ʜᴇʟᴘ ᴀɴᴅ ᴄᴏᴍᴍᴀɴᴅs"), callback_data="mike:help", style=PRIMARY),
         btn(fx("ᴍᴀɪɴ ᴄʜᴀɴɴᴇʟ"), url=config.FORCE_JOIN_URL, style=SUCCESS)],
    ])


def register(bot):
    @bot.on_chat_member_updated()
    async def _member_update(_, update: ChatMemberUpdated):
        chat = update.chat
        # Welcomes are for groups only. In a channel this handler used
        # to fire on every new subscriber and try to post the welcome
        # photo INTO the channel, which Telegram rejects
        # (REPLY_TO_MONOFORUM_PEER_INVALID) — never act in channels.
        if chat is None or chat.type.value not in ("group", "supergroup",
                                                   "forum"):
            return
        old, new = update.old_chat_member, update.new_chat_member
        old_status = old.status if old else ChatMemberStatus.LEFT
        new_status = new.status if new else ChatMemberStatus.LEFT
        joined = (old_status in (ChatMemberStatus.LEFT, ChatMemberStatus.BANNED)
                  and new_status == ChatMemberStatus.MEMBER)
        if not joined or new is None or new.user is None:
            return
        user = new.user

        # The bot itself was added to a group.
        if bot.me and user.id == bot.me.id:
            text = (fx("ʜᴇʏ, ɪ ᴀᴍ ") + f"**{fx('ᴍɪᴋᴇ x ᴀssɪsᴛᴀɴᴛ')}**\n\n"
                    + fx("ᴛʜᴀɴᴋs ꜰᴏʀ ᴀᴅᴅɪɴɢ ᴍᴇ ᴛᴏ ") + f"**{chat.title}**.\n"
                    + fx("ᴘʟᴇᴀsᴇ ᴍᴀᴋᴇ ᴍᴇ ᴀɴ ᴀᴅᴍɪɴ ɪɴ ᴛʜɪs ɢʀᴏᴜᴘ — "
                         "ɪ ɴᴇᴇᴅ ᴀᴅᴍɪɴ ᴘᴇʀᴍɪssɪᴏɴ ᴛᴏ ᴡᴏʀᴋ (ᴍᴜsɪᴄ, "
                         "ᴍᴏᴅᴇʀᴀᴛɪᴏɴ ᴀɴᴅ ᴛᴀɢs).\n"
                         "ᴛᴀᴘ ʜᴇʟᴘ ᴛᴏ sᴇᴇ ᴀʟʟ ᴄᴏᴍᴍᴀɴᴅs."))
            photo = next_photo()
            kb = _kb(bot.me.username)
            try:
                if photo:
                    await bot.send_photo(chat.id, photo, caption=text,
                                         reply_markup=kb)
                else:
                    await bot.send_message(chat.id, text, reply_markup=kb)
            except Exception:
                pass
            return

        if user.is_bot:
            return
        if not await _welcome_enabled(chat.id):
            return
        template = await _welcome_text(chat.id)
        mention = f"[{user.first_name}](tg://user?id={user.id})"
        body = template.replace("{mention}", mention) \
                       .replace("{name}", user.first_name) \
                       .replace("{group}", chat.title or "")
        text = fx(body) if "{mention}" not in template else body
        # fx() would break the mention link, so format manually when a
        # placeholder was used: keep template as authored (already Gearscript
        # by default) and only convert the plain default path.
        if template == DEFAULT_WELCOME:
            text = (fx("ᴡᴇʟᴄᴏᴍᴇ ") + mention + fx(" ᴛᴏ ")
                    + f"**{chat.title}**!\n"
                    + fx("ɢʟᴀᴅ ᴛᴏ sᴇᴇ ʏᴏᴜ ʜᴇʀᴇ. ᴘʟᴇᴀsᴇ ʙᴇ ᴋɪɴᴅ, ɴᴏ "
                         "sᴘᴀᴍ, ᴀɴᴅ ᴇɴᴊᴏʏ ᴛʜᴇ ᴍᴜsɪᴄ.\n"
                         "ᴜsᴇ /help ᴛᴏ sᴇᴇ ᴡʜᴀᴛ ɪ ᴄᴀɴ ᴅᴏ."))
        photo = next_photo()
        kb = _kb(bot.me.username if bot.me else config.BOT_USERNAME)
        try:
            if photo:
                await bot.send_photo(chat.id, photo, caption=text,
                                     reply_markup=kb)
            else:
                await bot.send_message(chat.id, text, reply_markup=kb)
        except Exception:
            pass

    @bot.on_message(filters.command("welcome") & filters.group)
    async def _toggle(_, message: Message):
        from ..helpers import args_of, is_admin
        if not await is_admin(bot, message.chat.id, message.from_user.id):
            await message.reply_text(fx("ᴏɴʟʏ ɢʀᴏᴜᴘ ᴀᴅᴍɪɴs ᴄᴀɴ ᴄʜᴀɴɢᴇ ᴡᴇʟᴄᴏᴍᴇ sᴇᴛᴛɪɴɢs."))
            return
        arg = args_of(message).strip().lower()
        doc = await db.kv_get("greet", message.chat.id) or {}
        if arg in ("on", "off"):
            doc["enabled"] = arg == "on"
            await db.kv_set("greet", message.chat.id, doc)
            await message.reply_text(fx(f"ᴡᴇʟᴄᴏᴍᴇ ᴍᴇssᴀɢᴇs {arg}."))
        else:
            state = "ᴏɴ" if doc.get("enabled", True) else "ᴏꜰꜰ"
            await message.reply_text(fx(f"ᴡᴇʟᴄᴏᴍᴇ ᴍᴇssᴀɢᴇs ᴀʀᴇ {state}. "
                                        "ᴜsᴀɢᴇ: /welcome ᴏɴ|ᴏꜰꜰ, /setwelcome <ᴛᴇxᴛ>"))

    @bot.on_message(filters.command("setwelcome") & filters.group)
    async def _set(_, message: Message):
        from ..helpers import args_of, is_admin
        if not await is_admin(bot, message.chat.id, message.from_user.id):
            await message.reply_text(fx("ᴏɴʟʏ ɢʀᴏᴜᴘ ᴀᴅᴍɪɴs ᴄᴀɴ sᴇᴛ ᴛʜᴇ ᴡᴇʟᴄᴏᴍᴇ ᴛᴇxᴛ."))
            return
        text = args_of(message)
        if not text:
            await message.reply_text(fx("ᴜsᴀɢᴇ: /setwelcome <ᴛᴇxᴛ> — "
                                        "ᴘʟᴀᴄᴇʜᴏʟᴅᴇʀs: {mention} {name} {group}"))
            return
        doc = await db.kv_get("greet", message.chat.id) or {}
        doc["text"] = text
        doc.setdefault("enabled", True)
        await db.kv_set("greet", message.chat.id, doc)
        await message.reply_text(fx("ᴡᴇʟᴄᴏᴍᴇ ᴛᴇxᴛ sᴀᴠᴇᴅ."))
