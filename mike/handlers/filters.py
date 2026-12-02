# Mike X Assistant — built by Lula Coder
"""Chat filters for Mike X Assistant — Rose-style keyword auto-replies.

Admins save a trigger with /filter; whenever the trigger is said in the
group, the bot replies with the saved text or media.

Supported (per the Rose reference the owner supplied):
- quoted triggers for sentences: /filter "hello friend" ...
- several triggers at once: /filter (hi, hey, "hi there") ...
- match modes: "exact:hi" (whole message), "prefix:hi" (starts with)
- random answers separated by a line containing only %%%
- fillings: {first} {last} {fullname} {username} {mention} {id} {chatname}
- permission fillings: {admin} (admins only), {user} (non-admins only —
  an admin can still force it by saying "<trigger> force")
- {allow_bot} lets other bots trigger; "<trigger> noformat" shows the
  raw saved text instead of the formatted reply
- behaviour fillings: {protect}, {nonotif}, {preview}, {preview:top},
  {mediaspoiler} (media), {replytag} (reply to the replied-to message)
- URL buttons: [Text](buttonurl://link), [Text](buttonurl#primary://link),
  append :same inside the brackets to keep a button on the same row
- media filters: reply to a photo/GIF/sticker/etc with /filter <trigger>

Filters are stored per chat in the db (Mongo when available, else RAM).
Removal is /stop <trigger> (only acts when the word is a saved filter,
otherwise the music /stop keeps working) and /stopall for everything.
"""
import logging
import random
import re

from pyrogram import filters as pf
from pyrogram.types import Message

from .. import db
from ..font import fx
from ..helpers import args_of, is_admin
from ..keyboards import DANGER, PRIMARY, SUCCESS, btn, markup

log = logging.getLogger("mike.filters")

COLL = "filters"
MAX_FILTERS = 50

_BUTTON_RE = re.compile(
    r"\[([^\]]+)\]\(buttonurl(?:#(primary|success|danger))?://([^)\s]+?)"
    r"(:same)?\)")
_FILLING_RE = re.compile(r"\{(first|last|fullname|username|mention|id|"
                         r"chatname)\}")
_CONTROL_TOKENS = ("{admin}", "{user}", "{allow_bot}", "{protect}",
                   "{nonotif}", "{preview:top}", "{preview}",
                   "{mediaspoiler}", "{replytag}", "{rules:same}", "{rules}")


# ---------------------------------------------------------------- storage
async def _load(chat_id: int) -> dict:
    doc = await db.kv_get(COLL, chat_id) or {}
    return dict(doc.get("items") or {})


async def _save(chat_id: int, items: dict):
    await db.kv_set(COLL, chat_id, {"items": items})


# ---------------------------------------------------------------- parsing
def _split_trigger_list(raw: str) -> list[str]:
    """Split '(a, b, "c d")' contents on commas that are outside quotes."""
    out, cur, quote = [], [], None
    for ch in raw:
        if quote:
            if ch == quote:
                quote = None
            else:
                cur.append(ch)
        elif ch in "\"'":
            quote = ch
        elif ch == ",":
            out.append("".join(cur).strip())
            cur = []
        else:
            cur.append(ch)
    out.append("".join(cur).strip())
    return [t.lower() for t in out if t]


def _parse_args(args: str):
    """Return (triggers, reply_text) from the text after /filter."""
    args = args.strip()
    if not args:
        return [], ""
    if args.startswith("("):
        depth, quote, end = 0, None, -1
        for i, ch in enumerate(args):
            if quote:
                if ch == quote:
                    quote = None
            elif ch in "\"'":
                quote = ch
            elif ch == "(":
                depth += 1
            elif ch == ")":
                depth -= 1
                if depth == 0:
                    end = i
                    break
        if end > 0:
            return _split_trigger_list(args[1:end]), args[end + 1:].strip()
    if args[0] in "\"'":
        q = args[0]
        end = args.find(q, 1)
        if end > 1:
            return [args[1:end].strip().lower()], args[end + 1:].strip()
    parts = args.split(None, 1)
    trigger = parts[0].strip("\"'").lower()
    return [trigger], (parts[1].strip() if len(parts) > 1 else "")


def _match_mode(trigger: str):
    if trigger.startswith("exact:"):
        return "exact", trigger[6:]
    if trigger.startswith("prefix:"):
        return "prefix", trigger[7:]
    return "contains", trigger


def _matches(trigger: str, text: str) -> bool:
    mode, needle = _match_mode(trigger)
    if not needle:
        return False
    if mode == "exact":
        return text == needle
    if mode == "prefix":
        return text.startswith(needle)
    if " " in needle:
        return needle in text
    return re.search(r"(?<!\w)" + re.escape(needle) + r"(?!\w)",
                     text) is not None


def _fillings(text: str, message: Message) -> str:
    user = message.from_user
    first = (user.first_name or "") if user else ""
    last = (user.last_name or "") if user else ""
    mention = (f"[{first}](tg://user?id={user.id})"
               if user else first)

    def sub(m):
        kind = m.group(1)
        if kind == "first":
            return first
        if kind == "last":
            return last
        if kind == "fullname":
            return f"{first} {last}".strip()
        if kind == "username":
            return f"@{user.username}" if user and user.username else mention
        if kind == "mention":
            return mention
        if kind == "id":
            return str(user.id) if user else ""
        if kind == "chatname":
            return message.chat.title or ""
        return m.group(0)

    return _FILLING_RE.sub(sub, text)


def _extract_buttons(text: str):
    """Pull [label](buttonurl://...) buttons out of the text.

    Returns (clean_text, reply_markup or None). Note buttons (#name)
    are dropped — Mike has no notes module."""
    rows, current = [], []

    def repl(m):
        label, style_name, url, same = m.groups()
        if url.startswith("#"):
            return ""
        style = {"primary": PRIMARY, "success": SUCCESS,
                 "danger": DANGER}.get(style_name or "", PRIMARY)
        button = btn(label, url=("https://" + url if "://" not in url
                                 else url), style=style)
        nonlocal current
        if same and current:
            current.append(button)
        else:
            if current:
                rows.append(current)
            current = [button]
        return ""

    clean = _BUTTON_RE.sub(repl, text)
    if current:
        rows.append(current)
    clean = re.sub(r"\n{3,}", "\n\n", clean).strip()
    return clean, (markup(rows) if rows else None)


def _media_of(msg):
    if msg is None:
        return "", ""
    if msg.photo:
        return "photo", msg.photo.file_id
    if msg.animation:
        return "animation", msg.animation.file_id
    if msg.video:
        return "video", msg.video.file_id
    if msg.sticker:
        return "sticker", msg.sticker.file_id
    if msg.document:
        return "document", msg.document.file_id
    if msg.audio:
        return "audio", msg.audio.file_id
    if msg.voice:
        return "voice", msg.voice.file_id
    return "", ""


# ---------------------------------------------------------------- sending
async def _send_filter(message: Message, entry: dict, admin: bool,
                       force: bool):
    raw = entry.get("text") or ""
    alternatives = [a.strip() for a in raw.split("\n%%%\n")]
    alternatives = [a for a in alternatives if a] or [raw]

    def allowed(alt: str) -> bool:
        if "{admin}" in alt and not admin:
            return False
        if "{user}" in alt and admin and not force:
            return False
        return True

    pool = [a for a in alternatives if allowed(a)]
    if not pool:
        return
    sender_is_bot = bool(message.from_user and message.from_user.is_bot)
    if sender_is_bot and not any("{allow_bot}" in a for a in pool):
        return
    chosen = random.choice(pool)

    protect = "{protect}" in chosen
    nonotif = "{nonotif}" in chosen
    spoiler = "{mediaspoiler}" in chosen
    preview_top = "{preview:top}" in chosen
    preview = preview_top or "{preview}" in chosen
    replytag = "{replytag}" in chosen
    for token in _CONTROL_TOKENS:
        chosen = chosen.replace(token, "")
    chosen = _fillings(chosen.strip(), message)
    chosen, buttons = _extract_buttons(chosen)

    target = message
    if replytag and message.reply_to_message is not None:
        target = message.reply_to_message

    media = entry.get("media") or ""
    file_id = entry.get("file_id") or ""
    kw = {"reply_markup": buttons}
    if protect:
        kw["protect_content"] = True
    if nonotif:
        kw["disable_notification"] = True
    try:
        if media == "photo":
            await target.reply_photo(file_id, caption=chosen or None,
                                     has_spoiler=spoiler, **kw)
        elif media == "animation":
            await target.reply_animation(file_id, caption=chosen or None,
                                          has_spoiler=spoiler, **kw)
        elif media == "video":
            await target.reply_video(file_id, caption=chosen or None,
                                      has_spoiler=spoiler, **kw)
        elif media == "sticker":
            await target.reply_sticker(file_id)
        elif media == "document":
            await target.reply_document(file_id, caption=chosen or None, **kw)
        elif media == "audio":
            await target.reply_audio(file_id, caption=chosen or None, **kw)
        elif media == "voice":
            await target.reply_voice(file_id)
        elif chosen:
            text_kw = dict(kw)
            if preview:
                try:
                    from pyrogram.types import LinkPreviewOptions
                    text_kw["link_preview_options"] = LinkPreviewOptions(
                        is_disabled=False, show_above_text=preview_top)
                except Exception:
                    text_kw["disable_web_page_preview"] = False
            else:
                text_kw["disable_web_page_preview"] = True
            await target.reply_text(chosen, **text_kw)
    except Exception as e:
        log.warning("filter send failed in %s: %s", message.chat.id, e)
        try:
            if chosen:
                from pyrogram.enums import ParseMode
                await target.reply_text(chosen, parse_mode=ParseMode.DISABLED)
        except Exception:
            pass


# ---------------------------------------------------------------- handlers
def register(bot):

    @bot.on_message(pf.command("filter") & pf.group)
    async def _add_filter(_, message: Message):
        if not await is_admin(bot, message.chat.id, message.from_user.id):
            await message.reply_text(fx("ᴏɴʟʏ ᴀᴅᴍɪɴs ᴄᴀɴ sᴀᴠᴇ ꜰɪʟᴛᴇʀs."))
            return
        triggers, inline_text = _parse_args(args_of(message))
        reply = message.reply_to_message
        if reply is not None:
            text = reply.text or reply.caption or ""
            media, file_id = _media_of(reply)
        else:
            text, media, file_id = inline_text, "", ""
        if not triggers or (not text and not file_id):
            await message.reply_text(fx(
                "ᴜsᴀɢᴇ: /filter <ᴛʀɪɢɢᴇʀ> <ʀᴇᴘʟʏ> — ᴏʀ ʀᴇᴘʟʏ ᴛᴏ ᴀ "
                "ᴍᴇssᴀɢᴇ ᴡɪᴛʜ /filter <ᴛʀɪɢɢᴇʀ>"))
            return
        items = await _load(message.chat.id)
        fresh = [t for t in triggers if t not in items]
        if len(items) + len(fresh) > MAX_FILTERS:
            await message.reply_text(fx(f"ꜰɪʟᴛᴇʀ ʟɪᴍɪᴛ ʀᴇᴀᴄʜᴇᴅ ({MAX_FILTERS})."))
            return
        entry = {"text": text, "media": media, "file_id": file_id}
        for t in triggers:
            items[t] = entry
        await _save(message.chat.id, items)
        shown = ", ".join(f"`{t}`" for t in triggers)
        await message.reply_text(fx("ꜰɪʟᴛᴇʀ sᴀᴠᴇᴅ: ") + shown)

    @bot.on_message(pf.command("filters") & pf.group)
    async def _list_filters(_, message: Message):
        items = await _load(message.chat.id)
        if not items:
            await message.reply_text(fx("ɴᴏ ꜰɪʟᴛᴇʀs ɪɴ ᴛʜɪs ᴄʜᴀᴛ ʏᴇᴛ."))
            return
        lines = [fx("ꜰɪʟᴛᴇʀs ɪɴ ᴛʜɪs ᴄʜᴀᴛ:")]
        lines += [f"• `{k}`" for k in sorted(items)]
        await message.reply_text("\n".join(lines))

    async def _remove(message: Message, keyword: str) -> bool:
        items = await _load(message.chat.id)
        if keyword not in items:
            return False
        del items[keyword]
        await _save(message.chat.id, items)
        await message.reply_text(fx("ꜰɪʟᴛᴇʀ sᴛᴏᴘᴘᴇᴅ: ") + f"`{keyword}`")
        return True

    # group=-1: runs before the music /stop. Only acts when the word is
    # a saved filter; a bare /stop or an unknown word falls through to
    # the music handler untouched.
    @bot.on_message(pf.command("stop") & pf.group, group=-1)
    async def _stop_filter(_, message: Message):
        keyword = args_of(message).strip().strip("\"'").lower()
        if not keyword:
            return
        items = await _load(message.chat.id)
        if keyword not in items:
            return
        if await is_admin(bot, message.chat.id, message.from_user.id):
            await _remove(message, keyword)
        else:
            await message.reply_text(fx("ᴏɴʟʏ ᴀᴅᴍɪɴs ᴄᴀɴ sᴛᴏᴘ ꜰɪʟᴛᴇʀs."))
        await message.stop_propagation()

    @bot.on_message(pf.command(["stopall", "clearfilters"]) & pf.group)
    async def _stop_all(_, message: Message):
        if not await is_admin(bot, message.chat.id, message.from_user.id):
            await message.reply_text(fx("ᴏɴʟʏ ᴀᴅᴍɪɴs ᴄᴀɴ sᴛᴏᴘ ꜰɪʟᴛᴇʀs."))
            return
        await db.kv_del(COLL, message.chat.id)
        await message.reply_text(fx("ᴀʟʟ ꜰɪʟᴛᴇʀs sᴛᴏᴘᴘᴇᴅ ɪɴ ᴛʜɪs ᴄʜᴀᴛ."))

    @bot.on_message(pf.command("delfilter") & pf.group)
    async def _del_filter(_, message: Message):
        if not await is_admin(bot, message.chat.id, message.from_user.id):
            await message.reply_text(fx("ᴏɴʟʏ ᴀᴅᴍɪɴs ᴄᴀɴ sᴛᴏᴘ ꜰɪʟᴛᴇʀs."))
            return
        keyword = args_of(message).strip().strip("\"'").lower()
        if not keyword or not await _remove(message, keyword):
            await message.reply_text(fx("ɴᴏ sᴜᴄʜ ꜰɪʟᴛᴇʀ. ᴜsᴀɢᴇ: /stop <ᴛʀɪɢɢᴇʀ>"))

    @bot.on_message(pf.text & pf.group, group=1)
    async def _trigger(_, message: Message):
        if message.from_user is None:
            return
        text = (message.text or "").strip()
        if not text or text.startswith("/"):
            return
        items = await _load(message.chat.id)
        if not items:
            return
        lower = text.lower()
        for trigger, entry in items.items():
            if not _matches(trigger, lower):
                continue
            _, needle = _match_mode(trigger)
            extra = lower.replace(needle, "", 1)
            words = extra.split()
            if "noformat" in words:
                raw = entry.get("text") or ""
                note = fx("ʀᴀᴡ ꜰɪʟᴛᴇʀ ᴄᴏɴᴛᴇɴᴛ:\n")
                if entry.get("media"):
                    note += fx(f"[{entry['media']} ᴀᴛᴛᴀᴄʜᴇᴅ]\n")
                try:
                    from pyrogram.enums import ParseMode
                    await message.reply_text(note + (raw or fx("(ɴᴏ ᴛᴇxᴛ)")),
                                             parse_mode=ParseMode.DISABLED)
                except Exception:
                    pass
                return
            admin = await is_admin(bot, message.chat.id,
                                    message.from_user.id)
            await _send_filter(message, entry, admin,
                               force=("force" in words and admin))
            return
