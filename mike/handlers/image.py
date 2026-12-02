# Mike X Assistant — built by Lula Coder
"""AI image generation for Mike X Assistant.

/img <prompt>, /imagine <prompt>, /generate <prompt>
Uses IMAGE_API_BASE/IMAGE_API_KEY from .env when set, otherwise the free
Pollinations fallback — no key needed.
Also: reply to a photo with /sticker to turn it into a sticker.
"""
import logging

from pyrogram import filters
from pyrogram.types import Message

from ..font import fx
from ..helpers import args_of, check_force_join
from ..image_api import generate_image

log = logging.getLogger("mike.image")


def register(bot):
    @bot.on_message(filters.command(["img", "imagine", "generate"]))
    async def _img(_, message: Message):
        if not await check_force_join(bot, message):
            return
        prompt = args_of(message)
        if not prompt and message.reply_to_message:
            prompt = message.reply_to_message.text or message.reply_to_message.caption or ""
        if not prompt:
            await message.reply_text(fx("ᴜsᴀɢᴇ: /img <ᴘʀᴏᴍᴘᴛ> — ᴇ.ɢ. /img ᴀ ᴄʏʙᴇʀᴘᴜɴᴋ ᴄɪᴛʏ ᴀᴛ ɴɪɢʜᴛ"))
            return
        wait = await message.reply_text(fx("ɢᴇɴᴇʀᴀᴛɪɴɢ ɪᴍᴀɢᴇ…"))
        try:
            url = await generate_image(prompt)
            caption = fx("ɪᴍᴀɢᴇ ʙʏ ") + f"**{fx('ᴍɪᴋᴇ x ᴀssɪsᴛᴀɴᴛ')}**\n" + fx(f"ᴘʀᴏᴍᴘᴛ: {prompt}")
            await message.reply_photo(url, caption=caption)
            try:
                await wait.delete()
            except Exception:
                pass
        except Exception as e:
            await wait.edit_text(fx(f"ɪᴍᴀɢᴇ ɢᴇɴᴇʀᴀᴛɪᴏɴ ꜰᴀɪʟᴇᴅ: {e}"))

    @bot.on_message(filters.command("sticker"))
    async def _sticker_from_photo(_, message: Message):
        src = message.reply_to_message
        if not (src and src.photo):
            await message.reply_text(fx("ʀᴇᴘʟʏ ᴛᴏ ᴀ ᴘʜᴏᴛᴏ ᴡɪᴛʜ /sticker ᴛᴏ ᴄᴏɴᴠᴇʀᴛ ɪᴛ."))
            return
        data = await bot.download_media(src.photo.file_id, in_memory=True)
        try:
            import io

            from PIL import Image
            img = Image.open(data).convert("RGBA")
            img.thumbnail((512, 512))
            out = io.BytesIO()
            img.save(out, format="WEBP")
            out.name = "sticker.webp"
            out.seek(0)
            await message.reply_sticker(out)
        except Exception as e:
            await message.reply_text(fx(f"sᴛɪᴄᴋᴇʀ ᴄᴏɴᴠᴇʀsɪᴏɴ ꜰᴀɪʟᴇᴅ: {e}"))
