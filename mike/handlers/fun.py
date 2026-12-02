# Mike X Assistant — built by Lula Coder
"""Fun commands for Mike X Assistant."""
import datetime
import logging
import random

from pyrogram import filters
from pyrogram.types import Message

from .. import config, db
from ..couples_card import (couples_card, fetch_avatar, ship_card,
                            ship_percentage)
from ..font import fx
from ..helpers import args_of, mention, resolve_target
from ..keyboards import DANGER, btn, markup

log = logging.getLogger("mike.fun")

RUNS = ["ʀᴀɴ ᴀᴡᴀʏ ꜰʀᴏᴍ ᴛʜᴇ ᴄʜᴀᴛ", "ɪs ᴄʜᴀsɪɴɢ ᴀ ʙᴜᴛᴛᴇʀꜰʟʏ",
        "ᴛʀɪᴘᴘᴇᴅ ᴏᴠᴇʀ ᴀ ᴄᴀʙʟᴇ ᴀɴᴅ ᴋᴇᴘᴛ ʀᴜɴɴɪɴɢ",
        "ɪs ᴏɴ ᴀ ᴄᴏꜰꜰᴇᴇ ʀᴜɴ", "ʀᴀɴ ᴛᴏ ᴛʜᴇ ɴᴇxᴛ ᴇᴘɪsᴏᴅᴇ"]
INSULTS = ["ʏᴏᴜ ᴀʀᴇ ᴀ ᴡᴀʟᴋɪɴɢ ʟᴏᴀᴅɪɴɢ sᴄʀᴇᴇɴ",
           "ᴇᴠᴇɴ ᴛʜᴇ ᴡɪꜰɪ ɢɪᴠᴇs ᴜᴘ ᴏɴ ʏᴏᴜ",
           "ʏᴏᴜʀ ʙʀᴀɪɴ ɪs sᴛɪʟʟ ɪɴ ʙᴇᴛᴀ",
           "ᴀ ᴘᴏᴛᴀᴛᴏ ʜᴀs ᴍᴏʀᴇ ᴘʀᴏᴄᴇssɪɴɢ ᴘᴏᴡᴇʀ"]
DECISIONS = ["ʏᴇs", "ɴᴏ", "ᴍᴀʏʙᴇ", "ᴅᴇꜰɪɴɪᴛᴇʟʏ ʏᴇs", "ᴀʙsᴏʟᴜᴛᴇʟʏ ɴᴏᴛ",
             "ᴀsᴋ ᴀɢᴀɪɴ ʟᴀᴛᴇʀ"]
ACTIONS = {
    "slap": "sʟᴀᴘᴘᴇᴅ", "punch": "ᴘᴜɴᴄʜᴇᴅ", "kick": "ᴋɪᴄᴋᴇᴅ",
    "hug": "ʜᴜɢɢᴇᴅ", "kiss": "ᴋɪssᴇᴅ", "dance": "ɪs ᴅᴀɴᴄɪɴɢ ᴡɪᴛʜ",
}
# Violent actions may never be used on the master (owner): the bot
# refuses with a scolding instead of sending the GIF.
VIOLENT = {"slap", "punch", "kick"}
_WEEB = str.maketrans("abcdefghijklmnopqrstuvwxyz",
                      "卂乃匚ᗪ乇千Ꮆ卄丨ﾌҜㄥ爪几ㄖ卩Ɋ尺丂ㄒㄩᐯ山乂ㄚ乙")


def register(bot):
    @bot.on_message(filters.command("runs"))
    async def _runs(_, message: Message):
        await message.reply_text(mention(message.from_user) + " " + fx(random.choice(RUNS)))

    @bot.on_message(filters.command("roll"))
    async def _roll(_, message: Message):
        await message.reply_text(fx(f"ʏᴏᴜ ʀᴏʟʟᴇᴅ: {random.randint(1, 6)} 🎲"))

    @bot.on_message(filters.command("toss"))
    async def _toss(_, message: Message):
        await message.reply_text(fx("ᴄᴏɪɴ ᴛᴏss: ") + fx(random.choice(["ʜᴇᴀᴅs", "ᴛᴀɪʟs"])))

    @bot.on_message(filters.command("insult"))
    async def _insult(_, message: Message):
        target = await resolve_target(bot, message) or message.from_user
        await message.reply_text(mention(target) + ", " + fx(random.choice(INSULTS)))

    @bot.on_message(filters.command("yes"))
    async def _yes(_, message: Message):
        await message.reply_text(fx("ʏᴇs. ✅"))

    @bot.on_message(filters.command("no"))
    async def _no(_, message: Message):
        await message.reply_text(fx("ɴᴏ. ❌"))

    @bot.on_message(filters.command("shrug"))
    async def _shrug(_, message: Message):
        await message.reply_text("¯\\_(ツ)_/¯")

    @bot.on_message(filters.command("decide"))
    async def _decide(_, message: Message):
        q = args_of(message)
        prefix = fx(f"ǫ: {q}\n") if q else ""
        await message.reply_text(prefix + fx("ᴅᴇᴄɪsɪᴏɴ: ") + fx(random.choice(DECISIONS)))

    @bot.on_message(filters.command("react"))
    async def _react(_, message: Message):
        src = message.reply_to_message or message
        emoji = args_of(message).strip() or random.choice(["🔥", "❤️", "👍", "😂", "🎵"])
        try:
            from pyrogram.types import Reaction
            await bot.send_reaction(message.chat.id, src.id, [Reaction(emoji=emoji)])
        except Exception:
            await message.reply_text(emoji)

    @bot.on_message(filters.command("shout"))
    async def _shout(_, message: Message):
        text = (args_of(message) or "ʜᴇʏ").upper()
        spaced = " ".join(list(text.replace(" ", "␣")))
        rows = [spaced] + [f"{ch} " + " ".join("·" for _ in text[1:]) for ch in text[1:]]
        await message.reply_text("```\n" + "\n".join(rows) + "\n```")

    @bot.on_message(filters.command("weebify"))
    async def _weebify(_, message: Message):
        text = args_of(message)
        if not text and message.reply_to_message:
            text = message.reply_to_message.text or ""
        await message.reply_text(text.lower().translate(_WEEB) if text
                                 else fx("ᴜsᴀɢᴇ: /weebify <ᴛᴇxᴛ>"))

    async def _action_gif(name: str) -> str:
        """Fetch a reaction GIF url for the action (nekos.best first —
        waifu.pics is unreachable on some networks — both free, no key)."""
        import httpx
        try:
            async with httpx.AsyncClient(timeout=10) as http:
                r = await http.get(f"https://nekos.best/api/v2/{name}")
                r.raise_for_status()
                results = r.json().get("results") or []
                if results:
                    return str(results[0].get("url") or "")
        except Exception as e:
            log.warning("nekos.best gif fetch failed for %s: %s", name, e)
        try:
            async with httpx.AsyncClient(timeout=10) as http:
                r = await http.get(f"https://api.waifu.pics/sfw/{name}")
                r.raise_for_status()
                return str(r.json().get("url") or "")
        except Exception as e:
            log.warning("waifu.pics gif fetch failed for %s: %s", name, e)
            return ""

    def _action(name):
        @bot.on_message(filters.command(name))
        async def _handler(_, message: Message):
            target = await resolve_target(bot, message)
            if target is None:
                await message.reply_text(fx(f"ʀᴇᴘʟʏ ᴛᴏ ᴀ ᴜsᴇʀ ᴏʀ /{name} @ᴜsᴇʀɴᴀᴍᴇ"))
                return
            if name in VIOLENT and target.id == config.OWNER_ID:
                # Never on the master: scold the attacker and slap back.
                text = (fx(f"ʙᴀᴋᴀ, ᴡʜʏ ᴀᴍ ɪ {name} ᴍʏ ᴍᴀsᴛᴇʀ!") + "\n"
                        + fx("Dani") + " " + fx(ACTIONS[name]) + " "
                        + mention(message.from_user))
                gif = await _action_gif(name)
                if gif:
                    try:
                        await message.reply_animation(gif, caption=text)
                        return
                    except Exception as e:
                        log.warning("slap-back gif send failed: %s", e)
                await message.reply_text(text)
                return
            verb = fx(ACTIONS[name])
            extra = " 💃" if name == "dance" else ""
            text = (mention(message.from_user) + " " + verb + " "
                    + mention(target) + extra)
            gif = await _action_gif(name)
            if gif:
                try:
                    await message.reply_animation(gif, caption=text)
                    return
                except Exception as e:
                    log.warning("action gif send failed for %s: %s", name, e)
            await message.reply_text(text)

    for _name in ACTIONS:
        _action(_name)

    @bot.on_message(filters.command("couples"))
    async def _couples(_, message: Message):
        if message.chat.type.value == "private":
            await message.reply_text(fx("ᴜsᴇ /couples ɪɴ ᴀ ɢʀᴏᴜᴘ."))
            return
        today = datetime.date.today()
        day = today.isoformat()
        stored = await db.get_couple(message.chat.id, day)
        user_a = user_b = None
        if stored:
            try:
                user_a, user_b = await bot.get_users(
                    [stored["a_id"], stored["b_id"]])
            except Exception:
                user_a = user_b = None
            if user_a is None:  # fall back to the names saved with the pair
                class _U:
                    pass
                user_a, user_b = _U(), _U()
                user_a.id, user_a.first_name = stored["a_id"], stored["a_name"]
                user_b.id, user_b.first_name = stored["b_id"], stored["b_name"]
        else:
            members = []
            async for m in bot.get_chat_members(message.chat.id, limit=200):
                if m.user and not m.user.is_bot:
                    members.append(m.user)
            if len(members) < 2:
                await message.reply_text(fx("ɴᴏᴛ ᴇɴᴏᴜɢʜ ᴍᴇᴍʙᴇʀs ʜᴇʀᴇ."))
                return
            user_a, user_b = random.sample(members, 2)
            await db.set_couple(message.chat.id, day, {
                "a_id": user_a.id, "a_name": user_a.first_name or "user",
                "b_id": user_b.id, "b_name": user_b.first_name or "user",
            })
        img1 = await fetch_avatar(bot, user_a.id)
        img2 = await fetch_avatar(bot, user_b.id)
        card = couples_card(img1, img2)
        nxt = (today + datetime.timedelta(days=1)).strftime("%d/%m/%Y")
        caption = (
            f"> {fx("TODAY'S SPOTLIGHT DUO")}\n"
            f"> ━━━━━━━━━━━━━━━\n"
            f"> {mention(user_a)} + {mention(user_b)} = ❤️\n"
            f"> {fx('NEXT SHUFFLE UNLOCKS ON')} • {nxt}"
        )
        uname = config.BOT_USERNAME or (bot.me.username if bot.me else "")
        kb = markup([[btn(fx("ADD ME IN ONE TAP"),
                          url=f"https://t.me/{uname}?startgroup=true",
                          style=DANGER)]])
        await message.reply_photo(card, caption=caption, reply_markup=kb)

    @bot.on_message(filters.command("ship"))
    async def _ship(_, message: Message):
        target = await resolve_target(bot, message)
        if target is None or message.from_user is None:
            await message.reply_text(
                fx("ʀᴇᴘʟʏ ᴛᴏ ᴀ ᴜsᴇʀ ᴏʀ ᴜsᴇ /ship @ᴜsᴇʀɴᴀᴍᴇ"))
            return
        me = message.from_user
        if target.id == me.id:
            await message.reply_text(fx("ʏᴏᴜ ᴄᴀɴɴᴏᴛ sʜɪᴘ ʏᴏᴜʀsᴇʟꜰ."))
            return
        day = datetime.date.today().isoformat()
        pct = ship_percentage(me.id, target.id, day)
        img1 = await fetch_avatar(bot, me.id)
        img2 = await fetch_avatar(bot, target.id)
        card = ship_card(img1, img2, me.first_name or "user",
                         target.first_name or "user", pct)
        caption = (
            f"{fx('SHIP')}\n"
            f"{fx('COUPLE:')} {mention(me)} ❤️ {mention(target)}\n"
            f"{fx('MATCH:')} {pct}%"
        )
        await message.reply_photo(card, caption=caption)
