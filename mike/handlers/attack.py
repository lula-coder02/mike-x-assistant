# Mike X Assistant — built by Lula Coder
"""Attack commands for Mike X Assistant.

/attack (group, as a reply to someone's message)
    The bot replies to that same message again and again with the
    attacker's own messages, one by one, with a set time gap.
    Usable by: group admins, promoted (auth) members, bot sudo users
    in ANY group, and the bot owner everywhere.
    If the attacker has not set any attack messages yet, the bot says
    so in the group and shows a DM button; the button opens the
    settings panel in the bot's DM.

/stopattack (group)
    Stops a running attack in this group.

/attack (DM)
    The settings panel:
      Set Msg    — send your attack messages, one per line
      Time       — gap in seconds between two replies (1-60)
      Set Emojis — emojis that get sprinkled into the messages:
                   at the end, and after every comma
      Emojis ON/OFF toggle, My Settings view, Reset All.
"""
import asyncio
import logging
import re

from pyrogram import filters
from pyrogram.types import CallbackQuery, Message

from .. import config, db
from ..font import fx
from ..helpers import is_admin, mention
from ..keyboards import DANGER, PRIMARY, SUCCESS, btn, markup

log = logging.getLogger("mike.attack")

_running: dict[int, asyncio.Task] = {}   # chat_id -> running attack task
_waiting: dict[int, str] = {}            # user_id -> "msg" | "time" | "emojis"
_MAX_MSGS = 50
_MAX_EMOJIS = 10


# --------------------------------------------------------------------------
# helpers
# --------------------------------------------------------------------------
async def _can_attack(bot, message: Message) -> bool:
    """Group admin, promoted (auth) member, or bot sudo/owner."""
    user = message.from_user
    if user is None:
        return False
    if await db.is_sudo(user.id):
        return True
    if await is_admin(bot, message.chat.id, user.id):
        return True
    return user.id in await db.auth_list(message.chat.id)


def _decorate(text: str, emojis: list[str], idx: int):
    """Sprinkle emojis into one attack message.

    With commas, every part gets an emoji before the comma flow:
    "bhai, tum kaha se ho, kya karte ho" becomes
    "bhai 😀, tum kaha se ho 😁, kya karte ho 🥰".
    Without commas the emoji lands at the end: "hello 😁".
    Emojis cycle through the set list. Returns (text, next_idx).
    """
    def nxt(i):
        return emojis[i % len(emojis)], i + 1

    if "," in text:
        parts = [p.strip() for p in text.split(",")]
        parts = [p for p in parts if p]
        out = []
        for p in parts:
            e, idx = nxt(idx)
            out.append(f"{p} {e}")
        return ", ".join(out), idx
    e, idx = nxt(idx)
    return f"{text} {e}", idx


_AUTO_DEL_DELAY = 10  # seconds after the attack ends


async def _delete_later(bot, chat_id: int, ids: list[int]):
    """Auto-delete: wipe the attack messages a few seconds after the
    attack finished (toggle lives in the DM settings panel)."""
    await asyncio.sleep(_AUTO_DEL_DELAY)
    for i in range(0, len(ids), 100):
        try:
            await bot.delete_messages(chat_id, ids[i:i + 100])
        except Exception as e:  # bot not admin there, messages gone...
            log.info("auto-delete in %s failed: %s", chat_id, e)
            return


async def _run_attack(bot, chat_id: int, target_msg_id, settings: dict,
                      tag_user=None):
    """Reply mode: every message replies to target_msg_id.
    Tag mode (tag_user set): no reply target — every message tags the
    user with a mention instead."""
    idx = 0
    sent: list[int] = []
    try:
        for i, raw in enumerate(settings["msgs"]):
            if i:
                await asyncio.sleep(settings["gap"])
            text = raw
            if settings["emoji_on"] and settings["emojis"]:
                text, idx = _decorate(raw, settings["emojis"], idx)
            if tag_user is not None:
                m = await bot.send_message(
                    chat_id, mention(tag_user) + " " + fx(text))
            else:
                m = await bot.send_message(chat_id, fx(text),
                                           reply_to_message_id=target_msg_id)
            if m is not None:
                sent.append(m.id)
        if settings.get("auto_del") and sent:
            asyncio.create_task(_delete_later(bot, chat_id, sent))
    except asyncio.CancelledError:
        raise
    except Exception as e:  # target deleted, bot muted, flood wait...
        log.info("attack in %s stopped early: %s", chat_id, e)
    finally:
        _running.pop(chat_id, None)


async def _resolve_target(bot, message: Message):
    """Target user from a reply, or from a tag: /attack @username / id.

    A tagged user must be a member of this group. Returns
    (user, error_text) — exactly one of the two is set.
    """
    if message.reply_to_message is not None:
        user = message.reply_to_message.from_user
        if user is None:
            return None, fx("that message has no user behind it.")
        return user, None
    parts = (message.text or "").split(None, 1)
    if len(parts) < 2 or not parts[1].strip():
        return None, (fx("reply to a user's message, or tag them: ")
                      + "<code>/attack @username</code>")
    token = parts[1].strip().split()[0].lstrip("@")
    try:
        key: object = int(token)
    except ValueError:
        key = token
    try:
        member = await bot.get_chat_member(message.chat.id, key)
    except Exception:
        return None, fx("that user is not in this group.")
    if member is None or member.user is None:
        return None, fx("that user is not in this group.")
    return member.user, None


async def _target_block(bot, target) -> str | None:
    """Why this target cannot be attacked, or None if he can be."""
    if getattr(target, "is_bot", False):
        return fx("shut up fucker are you dumb he is bot why am i "
                  "attack a bot")
    if target.id == config.OWNER_ID:
        return fx("he is my master — i cannot attack him.")
    if await db.is_protected(target.id):
        return fx("he is protected by my master — i cannot attack him.")
    return None


# --------------------------------------------------------------------------
# DM settings panel
# --------------------------------------------------------------------------
def _panel_text(s: dict) -> str:
    emojis = " ".join(s["emojis"]) if s["emojis"] else fx("none")
    text = (f"**{fx('attack settings')}**\n\n"
            + fx(f"messages set: {len(s['msgs'])}\n")
            + fx(f"time gap: {s['gap']} sec\n")
            + fx("emojis: ") + emojis + "\n"
            + fx(f"emoji in messages: {'on' if s['emoji_on'] else 'off'}\n")
            + fx(f"auto delete: {'on' if s['auto_del'] else 'off'}"
                 f"{' — attack messages are deleted 10 seconds after the attack ends' if s['auto_del'] else ''}\n\n")
            + fx("set your attack messages, the gap and the emojis "
                 "with the buttons below. example messages:\n")
            + "> \"hello\"\n> \"who are you\"\n> \"how are you\"\n"
              "> \"hii bhai\"")
    return text


def _panel_kb(s: dict):
    toggle_style = SUCCESS if s["emoji_on"] else DANGER
    toggle_label = "emojis: on" if s["emoji_on"] else "emojis: off"
    return markup([
        [btn(fx("set msg"), callback_data="attack:msg", style=PRIMARY),
         btn(fx("time"), callback_data="attack:time", style=SUCCESS)],
        [btn(fx("set emojis"), callback_data="attack:emojis", style=PRIMARY),
         btn(fx(toggle_label), callback_data="attack:toggle",
             style=toggle_style)],
        [btn(fx("auto del: on" if s["auto_del"] else "auto del: off"),
             callback_data="attack:autodel",
             style=SUCCESS if s["auto_del"] else DANGER)],
        [btn(fx("my settings"), callback_data="attack:view", style=PRIMARY),
         btn(fx("reset all"), callback_data="attack:reset", style=DANGER)],
        [btn(fx("close"), callback_data="attack:close", style=DANGER)],
    ])


async def _show_panel(message: Message):
    s = await db.get_attack(message.from_user.id)
    await message.reply_text(_panel_text(s), reply_markup=_panel_kb(s))


async def _edit_panel(query: CallbackQuery):
    s = await db.get_attack(query.from_user.id)
    try:
        await query.message.edit_text(_panel_text(s),
                                      reply_markup=_panel_kb(s))
    except Exception:
        pass


def register(bot):
    # Deep link from the group's "set in DM" button: /start attack
    @bot.on_message(filters.private & filters.regex(r"^/start attack"),
                    group=-1)
    async def _start_attack(_, message: Message):
        await _show_panel(message)
        await message.stop_propagation()

    # /attack in DM = the settings panel
    @bot.on_message(filters.private & filters.command("attack"))
    async def _attack_dm(_, message: Message):
        await _show_panel(message)

    # /attack in a group = fire on the replied message, or on a tagged
    # user (/attack @username) who must be a member of this group
    @bot.on_message(filters.group & filters.command("attack"))
    async def _attack_group(_, message: Message):
        if not await _can_attack(bot, message):
            await message.reply_text(
                fx("only group admins, promoted members and the bot "
                   "owner can use /attack."))
            return
        target, err = await _resolve_target(bot, message)
        if err is not None:
            await message.reply_text(err)
            return
        block = await _target_block(bot, target)
        if block is not None:
            await message.reply_text(block)
            return
        settings = await db.get_attack(message.from_user.id)
        if not settings["msgs"]:
            uname = bot.me.username if bot.me else config.BOT_USERNAME
            kb = markup([[btn(
                fx("dm — set attack messages"),
                url=f"https://t.me/{uname}?start=attack", style=PRIMARY)]])
            text = (f"**{fx('attack messages not set')}**\n\n"
                    + fx("you have not set your attack messages yet. "
                         "tap the button below, open my dm and set your "
                         "messages, time gap and emojis there — then "
                         "come back and use ")
                    + "<code>/attack</code>" + fx(" here."))
            await message.reply_text(text, reply_markup=kb)
            return
        if message.chat.id in _running:
            await message.reply_text(
                fx("an attack is already running here — ")
                + "<code>/stopattack</code>" + fx(" to stop it."))
            return
        if message.reply_to_message is not None:
            task = asyncio.create_task(_run_attack(
                bot, message.chat.id, message.reply_to_message.id,
                settings))
        else:
            task = asyncio.create_task(_run_attack(
                bot, message.chat.id, None, settings, tag_user=target))
        _running[message.chat.id] = task
        await message.reply_text(
            fx("attack started on ") + mention(target)
            + fx(f" — {len(settings['msgs'])} messages, "
                 f"{settings['gap']}s gap."))

    # /protect + /unprotect — owner only. Protected users (and the
    # owner himself) can never be attacked; everyone else can,
    # sudo users included.
    @bot.on_message(filters.group & filters.command("protect"))
    async def _protect(_, message: Message):
        if (message.from_user is None
                or message.from_user.id != config.OWNER_ID):
            await message.reply_text(
                fx("only my owner can protect users."))
            return
        target, err = await _resolve_target(bot, message)
        if err is not None:
            await message.reply_text(err)
            return
        if target.id == config.OWNER_ID:
            await message.reply_text(
                fx("you are my master — you are already untouchable."))
            return
        await db.protect_add(target.id)
        await message.reply_text(
            fx("protected: ") + mention(target)
            + fx(" — nobody can attack him now."))

    @bot.on_message(filters.group & filters.command("unprotect"))
    async def _unprotect(_, message: Message):
        if (message.from_user is None
                or message.from_user.id != config.OWNER_ID):
            await message.reply_text(
                fx("only my owner can unprotect users."))
            return
        target, err = await _resolve_target(bot, message)
        if err is not None:
            await message.reply_text(err)
            return
        if not await db.is_protected(target.id):
            await message.reply_text(
                mention(target) + fx(" is not protected."))
            return
        await db.protect_remove(target.id)
        await message.reply_text(
            fx("protection removed: ") + mention(target)
            + fx(" — he can be attacked now."))

    @bot.on_message(filters.group & filters.command("stopattack"))
    async def _stop_attack(_, message: Message):
        if not await _can_attack(bot, message):
            await message.reply_text(
                fx("only group admins, promoted members and the bot "
                   "owner can use /stopattack."))
            return
        task = _running.pop(message.chat.id, None)
        if task is None:
            await message.reply_text(fx("no attack is running here."))
            return
        task.cancel()
        await message.reply_text(fx("attack stopped."))

    # --------------------------------------------------------------
    # panel buttons
    # --------------------------------------------------------------
    @bot.on_callback_query(filters.regex(r"^attack:"))
    async def _panel_cb(_, query: CallbackQuery):
        action = query.data.split(":", 1)[1]
        uid = query.from_user.id
        if action == "close":
            _waiting.pop(uid, None)
            try:
                await query.message.delete()
            except Exception:
                pass
            await query.answer()
            return
        if action == "panel":
            _waiting.pop(uid, None)
            await _edit_panel(query)
            await query.answer()
            return
        if action == "toggle":
            s = await db.get_attack(uid)
            s["emoji_on"] = not s["emoji_on"]
            await db.set_attack(uid, s)
            await _edit_panel(query)
            await query.answer(
                fx("emojis on" if s["emoji_on"] else "emojis off"))
            return
        if action == "autodel":
            s = await db.get_attack(uid)
            s["auto_del"] = not s["auto_del"]
            await db.set_attack(uid, s)
            await _edit_panel(query)
            await query.answer(
                fx("auto delete on — attack messages will be deleted "
                   "10 seconds after the attack ends"
                   if s["auto_del"] else "auto delete off"))
            return
        if action == "reset":
            await db.del_attack(uid)
            _waiting.pop(uid, None)
            await _edit_panel(query)
            await query.answer(fx("all attack settings cleared."))
            return
        if action == "view":
            s = await db.get_attack(uid)
            if s["msgs"]:
                msgs = "\n".join(f"> \"{m}\"" for m in s["msgs"])
            else:
                msgs = "> " + fx("no messages set yet")
            emojis = " ".join(s["emojis"]) if s["emojis"] else fx("none")
            text = (f"**{fx('your attack settings')}**\n\n"
                    + fx(f"time gap: {s['gap']} sec\n")
                    + fx("emojis: ") + emojis + "\n"
                    + fx("emoji in messages: "
                         f"{'on' if s['emoji_on'] else 'off'}\n")
                    + fx("auto delete: "
                         f"{'on' if s['auto_del'] else 'off'}\n\n")
                    + fx("your messages:\n") + msgs)
            kb = markup([[btn(fx("back"), callback_data="attack:panel",
                              style=PRIMARY)]])
            try:
                await query.message.edit_text(text, reply_markup=kb)
            except Exception:
                pass
            await query.answer()
            return
        if action in ("msg", "time", "emojis"):
            _waiting[uid] = action
            kb = markup([[btn(fx("back"), callback_data="attack:panel",
                              style=DANGER)]])
            if action == "msg":
                text = (f"**{fx('set attack messages')}**\n\n"
                        + fx("send your attack messages now — one "
                             "message per line. quotes are optional, "
                             f"max {_MAX_MSGS} messages. example:\n")
                        + "> \"hello\"\n> \"who are you\"\n"
                          "> \"how are you\"\n> \"nothing\"\n"
                          "> \"meri marzi kuch bhi msg likhu\"\n"
                          "> \"hii bhai\"")
            elif action == "time":
                text = (f"**{fx('set time gap')}**\n\n"
                        + fx("send the gap in seconds between two "
                             "replies (1 to 60). example: send 10 and "
                             "the bot will wait 10 seconds between "
                             "messages."))
            else:
                text = (f"**{fx('set emojis')}**\n\n"
                        + fx("send the emojis you want inside your "
                             "attack messages, separated by spaces. "
                             "example:\n")
                        + "> 😁 🥰 😂")
            try:
                await query.message.edit_text(text, reply_markup=kb)
            except Exception:
                pass
            await query.answer()
            return
        await query.answer()

    # --------------------------------------------------------------
    # DM text input for the panel (only while a Set button is armed)
    # --------------------------------------------------------------
    @bot.on_message(filters.private & filters.text, group=9)
    async def _panel_input(_, message: Message):
        uid = message.from_user.id if message.from_user else None
        state = _waiting.get(uid)
        if state is None:
            return
        text = (message.text or "").strip()
        if text.startswith("/"):
            _waiting.pop(uid, None)
            return  # let the command handlers have it
        s = await db.get_attack(uid)
        if state == "msg":
            lines = []
            for line in text.splitlines():
                line = line.strip().strip('"').strip()
                if line:
                    lines.append(line[:200])
            if not lines:
                await message.reply_text(
                    fx("no message found — send at least one line."))
                return
            s["msgs"] = lines[:_MAX_MSGS]
            done = fx(f"saved {len(s['msgs'])} attack messages.")
        elif state == "time":
            m = re.search(r"\d+", text)
            if not m:
                await message.reply_text(
                    fx("send a number — the gap in seconds (1 to 60)."))
                return
            s["gap"] = max(1, min(60, int(m.group())))
            done = fx(f"time gap set to {s['gap']} seconds.")
        else:  # emojis
            tokens = [t for t in re.split(r"[\s,]+", text) if t]
            if not tokens:
                await message.reply_text(fx("send at least one emoji."))
                return
            s["emojis"] = tokens[:_MAX_EMOJIS]
            done = fx("emojis saved: ") + " ".join(s["emojis"])
        await db.set_attack(uid, s)
        _waiting.pop(uid, None)
        await message.reply_text(done)
        await _show_panel(message)
        await message.stop_propagation()
