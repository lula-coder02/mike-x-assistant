# Mike X Assistant — built by Lula Coder
"""Utility commands for Mike X Assistant."""
import io
import logging
import time
from datetime import datetime, timezone

from pyrogram import filters
from pyrogram.types import Message

from .. import db
from ..font import fx
from ..helpers import args_of, mention, resolve_target
from ..photos import next_photo

log = logging.getLogger("mike.utility")
START_TIME = time.time()


def register(bot):
    @bot.on_message(filters.command("ping"))
    async def _ping(_, message: Message):
        t0 = time.time()
        m = await message.reply_text(fx("ᴘɪɴɢɪɴɢ…"))
        ms = int((time.time() - t0) * 1000)
        await m.edit_text(fx(f"ᴘᴏɴɢ! {ms} ᴍs"))

    @bot.on_message(filters.command("alive"))
    async def _alive(_, message: Message):
        up = int(time.time() - START_TIME)
        h, rem = divmod(up, 3600)
        mnt, s = divmod(rem, 60)
        text = (fx("ɪ ᴀᴍ ᴀʟɪᴠᴇ — ") + f"**{fx('ᴍɪᴋᴇ x ᴀssɪsᴛᴀɴᴛ')}**\n"
                + fx(f"ᴜᴘᴛɪᴍᴇ: {h}ʜ {mnt}ᴍ {s}s"))
        photo = next_photo()
        if photo:
            await message.reply_photo(photo, caption=text)
        else:
            await message.reply_text(text)

    @bot.on_message(filters.command("id"))
    async def _id(_, message: Message):
        lines = [fx(f"ᴛʜɪs ᴄʜᴀᴛ ɪᴅ: `{message.chat.id}`")]
        if message.from_user:
            lines.append(fx(f"ʏᴏᴜʀ ɪᴅ: `{message.from_user.id}`"))
        if message.reply_to_message and message.reply_to_message.from_user:
            u = message.reply_to_message.from_user
            lines.append(fx(f"ʀᴇᴘʟɪᴇᴅ ᴜsᴇʀ ɪᴅ: `{u.id}`"))
        await message.reply_text("\n".join(lines))

    @bot.on_message(filters.command("info"))
    async def _info(_, message: Message):
        user = await resolve_target(bot, message) or message.from_user
        if user is None:
            await message.reply_text(fx("ᴜsᴀɢᴇ: /info @ᴜsᴇʀɴᴀᴍᴇ ᴏʀ ʀᴇᴘʟʏ ᴛᴏ ᴀ ᴜsᴇʀ"))
            return
        text = (fx("ᴜsᴇʀ ɪɴꜰᴏ:\n")
                + fx(f"ɴᴀᴍᴇ: {user.first_name}\n")
                + fx(f"ɪᴅ: `{user.id}`\n")
                + (fx(f"ᴜsᴇʀɴᴀᴍᴇ: @{user.username}\n") if user.username else "")
                + fx(f"ʙᴏᴛ: {'ʏᴇs' if user.is_bot else 'ɴᴏ'}"))
        await message.reply_text(text)

    @bot.on_message(filters.command("lang"))
    async def _lang(_, message: Message):
        arg = args_of(message).strip().lower()
        if arg in ("en", "hi", "english", "hindi"):
            lang = "hi" if arg in ("hi", "hindi") else "en"
            await db.set_lang(message.chat.id, lang)
            await message.reply_text(fx(f"ʟᴀɴɢᴜᴀɢᴇ sᴇᴛ ᴛᴏ {lang}."))
        else:
            cur = await db.get_lang(message.chat.id)
            await message.reply_text(fx(f"ᴄᴜʀʀᴇɴᴛ ʟᴀɴɢᴜᴀɢᴇ: {cur}. ᴜsᴀɢᴇ: /lang ᴇɴ|ʜɪ"))

    @bot.on_message(filters.command("afk"))
    async def _afk(_, message: Message):
        reason = args_of(message) or fx("ᴀᴡᴀʏ")
        await db.set_afk(message.from_user.id, reason)
        await message.reply_text(fx("ʏᴏᴜ ᴀʀᴇ ɴᴏᴡ ᴀꜰᴋ: ") + reason)

    @bot.on_message(filters.command("afkdel"))
    async def _afkdel(_, message: Message):
        await db.del_afk(message.from_user.id)
        await message.reply_text(fx("ᴀꜰᴋ ʀᴇᴍᴏᴠᴇᴅ."))

    # AFK watcher: announce returns and notify when an AFK user is mentioned.
    @bot.on_message(filters.group & ~filters.service & ~filters.command("afk"), group=8)
    async def _afk_watch(_, message: Message):
        if not message.from_user:
            return
        if await db.get_afk(message.from_user.id):
            await db.del_afk(message.from_user.id)
            await message.reply_text(fx("ᴡᴇʟᴄᴏᴍᴇ ʙᴀᴄᴋ, ") + mention(message.from_user)
                                     + fx(" — ᴀꜰᴋ ʀᴇᴍᴏᴠᴇᴅ."))
        if message.reply_to_message and message.reply_to_message.from_user:
            reason = await db.get_afk(message.reply_to_message.from_user.id)
            if reason:
                await message.reply_text(
                    mention(message.reply_to_message.from_user)
                    + fx(" ɪs ᴀꜰᴋ: ") + reason)

    @bot.on_message(filters.command("tr"))
    async def _tr(_, message: Message):
        text = args_of(message)
        if not text and message.reply_to_message:
            text = message.reply_to_message.text or ""
        if not text:
            await message.reply_text(fx("ᴜsᴀɢᴇ: /tr <ᴛᴇxᴛ> — ᴛʀᴀɴsʟᴀᴛᴇs ᴛᴏ ᴇɴɢʟɪsʜ (ᴅᴇᴇᴘʟ)"))
            return
        try:
            import httpx
            async with httpx.AsyncClient(timeout=20) as http:
                r = await http.get(
                    "https://api.mymemory.translated.net/get",
                    params={"q": text, "langpair": "auto|en"})
                data = r.json()
            out = (data.get("responseData") or {}).get("translatedText", "")
            await message.reply_text(out or fx("ᴛʀᴀɴsʟᴀᴛɪᴏɴ ꜰᴀɪʟᴇᴅ."))
        except Exception as e:
            await message.reply_text(fx(f"ᴛʀᴀɴsʟᴀᴛɪᴏɴ ꜰᴀɪʟᴇᴅ: {e}"))

    async def _elevenlabs_tts(text: str) -> io.BytesIO:
        """Generate speech with ElevenLabs; raises on any failure."""
        from .. import config

        import httpx

        url = (f"https://api.elevenlabs.io/v1/text-to-speech/"
               f"{config.ELEVENLABS_VOICE_ID}")
        async with httpx.AsyncClient(timeout=60, trust_env=False) as http:
            r = await http.post(
                url,
                headers={"xi-api-key": config.ELEVENLABS_API_KEY.strip(),
                         "Accept": "audio/mpeg",
                         "Content-Type": "application/json"},
                json={"text": text,
                      "model_id": config.ELEVENLABS_MODEL,
                      "voice_settings": {"stability": 0.5,
                                         "similarity_boost": 0.75}})
            if r.status_code != 200:
                raise RuntimeError(
                    f"ElevenLabs {r.status_code}: {r.text[:300]}")
            r.raise_for_status()
        buf = io.BytesIO(r.content)
        buf.name = "tts.mp3"
        buf.seek(0)
        return buf

    @bot.on_message(filters.command("tts"))
    async def _tts(_, message: Message):
        text = args_of(message)
        if not text and message.reply_to_message:
            text = message.reply_to_message.text or ""
        if not text:
            await message.reply_text(fx("ᴜsᴀɢᴇ: /tts <ᴛᴇxᴛ>"))
            return
        text = text[:500]
        from .. import config

        if config.ELEVENLABS_API_KEY:
            try:
                buf = await _elevenlabs_tts(text)
                await message.reply_audio(buf, title=fx("ᴛᴛs"))
                return
            except Exception as e:
                log.warning("ElevenLabs TTS failed, using gTTS: %s", e)
        try:
            from gtts import gTTS
            buf = io.BytesIO()
            gTTS(text=text, lang="en").write_to_fp(buf)
            buf.name = "tts.mp3"
            buf.seek(0)
            await message.reply_audio(buf, title=fx("ᴛᴛs"))
        except Exception as e:
            await message.reply_text(fx(f"ᴛᴛs ꜰᴀɪʟᴇᴅ: {e}"))

    @bot.on_message(filters.command("q"))
    async def _quote(_, message: Message):
        if not message.reply_to_message or not message.reply_to_message.from_user:
            await message.reply_text(fx("ʀᴇᴘʟʏ ᴛᴏ ᴀ ᴍᴇssᴀɢᴇ ᴛᴏ ǫᴜᴏᴛᴇ ɪᴛ."))
            return
        src = message.reply_to_message
        body = src.text or src.caption or ""
        await message.reply_text(
            f"> {fx(body)}\n— " + mention(src.from_user))

    @bot.on_message(filters.command("st"))
    async def _sticker_reply(_, message: Message):
        if message.reply_to_message and (message.reply_to_message.photo
                                         or message.reply_to_message.document):
            media = message.reply_to_message.photo or message.reply_to_message.document
            data = await bot.download_media(media.file_id, in_memory=True)
            data.seek(0)
            await message.reply_sticker(data)
        else:
            await message.reply_text(fx("ʀᴇᴘʟʏ ᴛᴏ ᴀ ᴘʜᴏᴛᴏ ᴡɪᴛʜ /st ᴛᴏ ᴍᴀᴋᴇ ɪᴛ ᴀ sᴛɪᴄᴋᴇʀ."))

    @bot.on_message(filters.command("stickerid"))
    async def _stickerid(_, message: Message):
        src = message.reply_to_message
        if src and src.sticker:
            await message.reply_text(fx("sᴛɪᴄᴋᴇʀ ɪᴅ: ") + f"`{src.sticker.file_id}`")
        else:
            await message.reply_text(fx("ʀᴇᴘʟʏ ᴛᴏ ᴀ sᴛɪᴄᴋᴇʀ ᴡɪᴛʜ /stickerid."))

    @bot.on_message(filters.command("tiny"))
    async def _tiny(_, message: Message):
        src = message.reply_to_message
        if not (src and src.sticker):
            await message.reply_text(fx("ʀᴇᴘʟʏ ᴛᴏ ᴀ sᴛɪᴄᴋᴇʀ ᴡɪᴛʜ /tiny ᴛᴏ sʜʀɪɴᴋ ɪᴛ."))
            return
        data = await bot.download_media(src.sticker.file_id, in_memory=True)
        try:
            from PIL import Image
            img = Image.open(data).convert("RGBA")
            img.thumbnail((128, 128))
            out = io.BytesIO()
            img.save(out, format="WEBP")
            out.name = "tiny.webp"
            out.seek(0)
            await message.reply_sticker(out)
        except Exception as e:
            await message.reply_text(fx(f"ᴛɪɴʏ ꜰᴀɪʟᴇᴅ: {e}"))

    @bot.on_message(filters.command("sg"))
    async def _sg(_, message: Message):
        user = await resolve_target(bot, message)
        if user is None:
            await message.reply_text(fx("ᴜsᴀɢᴇ: /sg @ᴜsᴇʀɴᴀᴍᴇ — sʜᴏᴡs ᴘʀᴏꜰɪʟᴇ ᴘʜᴏᴛᴏs"))
            return
        photos = [p async for p in bot.get_user_profile_photos(user.id, limit=3)]
        if not photos:
            await message.reply_text(fx("ɴᴏ ᴘʀᴏꜰɪʟᴇ ᴘʜᴏᴛᴏs ꜰᴏᴜɴᴅ."))
            return
        for p in photos:
            await message.reply_photo(p.file_id)

    # Track seen chats/users for /stats and broadcast. Private chats
    # count too: a user who only talks to the bot in DM must still
    # receive broadcasts, so note them as a user (their DM chat id is
    # their user id).
    @bot.on_message(filters.group | filters.private, group=10)
    async def _note(_, message: Message):
        if message.chat.type.value == "private":
            if message.from_user:
                await db.note_user(message.from_user.id,
                                   message.from_user.first_name or "")
                await db.note_dm_user(message.from_user.id,
                                      message.from_user.first_name or "",
                                      message.from_user.username or "")
            return
        await db.note_chat(message.chat.id, message.chat.title or "")
        if message.from_user:
            await db.note_user(message.from_user.id,
                               message.from_user.first_name or "")
