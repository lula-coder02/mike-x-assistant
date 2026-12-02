# Mike X Assistant — built by Lula Coder
"""Sudo / owner commands and join-request tools for Mike X Assistant."""
import asyncio
import io
import logging
import os
import sys

from pyrogram import filters
from pyrogram.types import ChatJoinRequest, Message

from .. import config, db
from ..font import fx
from ..helpers import args_of, resolve_target
from ..queue_manager import queues

log = logging.getLogger("mike.sudo")

_autoapprove: set[int] = set()
_join_log: dict[int, list[str]] = {}


def register(bot, assistant=None):
    def sudo_only(fn):
        async def wrapper(_, message: Message):
            if not message.from_user or not await db.is_sudo(message.from_user.id):
                return
            return await fn(_, message)
        return wrapper

    @bot.on_message(filters.command("sudolist"))
    @sudo_only
    async def _sudolist(_, message: Message):
        ids = sorted(set(config.SUDO_USERS) | set(await db.sudo_list()))
        await message.reply_text(fx("sᴜᴅᴏ ᴜsᴇʀs: ") + ", ".join(map(str, ids)))

    @bot.on_message(filters.command("addsudo"))
    @sudo_only
    async def _addsudo(_, message: Message):
        user = await resolve_target(bot, message)
        if user is None:
            await message.reply_text(fx("ᴜsᴀɢᴇ: ʀᴇᴘʟʏ ᴏʀ /addsudo @ᴜsᴇʀɴᴀᴍᴇ"))
            return
        await db.sudo_add(user.id)
        await message.reply_text(fx(f"sᴜᴅᴏ ᴀᴅᴅᴇᴅ: {user.id}"))

    @bot.on_message(filters.command("rmsudo"))
    @sudo_only
    async def _rmsudo(_, message: Message):
        user = await resolve_target(bot, message)
        if user is None:
            await message.reply_text(fx("ᴜsᴀɢᴇ: ʀᴇᴘʟʏ ᴏʀ /rmsudo @ᴜsᴇʀɴᴀᴍᴇ"))
            return
        if user.id == config.OWNER_ID:
            await message.reply_text(fx("ᴛʜᴇ ᴏᴡɴᴇʀ ᴄᴀɴɴᴏᴛ ʙᴇ ʀᴇᴍᴏᴠᴇᴅ."))
            return
        await db.sudo_remove(user.id)
        await message.reply_text(fx(f"sᴜᴅᴏ ʀᴇᴍᴏᴠᴇᴅ: {user.id}"))

    @bot.on_message(filters.command("broadcast"))
    @sudo_only
    async def _broadcast(_, message: Message):
        text = args_of(message)
        src = message.reply_to_message
        if not text and not src:
            await message.reply_text(fx("ᴜsᴀɢᴇ: /broadcast <ᴛᴇxᴛ> ᴏʀ ʀᴇᴘʟʏ ᴛᴏ ᴀ ᴍᴇssᴀɢᴇ. "
                                        "ꜰʟᴀɢs: -user (ᴜsᴇʀs ᴏɴʟʏ), -nochat, -copy"))
            return
        to_users = "-user" in (message.text or "") or "-nochat" not in (message.text or "")
        to_chats = "-nochat" not in (message.text or "")
        copy_mode = "-copy" in (message.text or "")
        clean = text.replace("-user", "").replace("-nochat", "").replace("-copy", "").strip()
        targets = []
        if to_chats:
            targets += await db.all_chats()
        if to_users:
            targets += [u for u in await db.all_users() if u not in targets]
        sent = failed = 0
        status = await message.reply_text(
            fx(f"ʙʀᴏᴀᴅᴄᴀsᴛ sᴛᴀʀᴛᴇᴅ — {len(targets)} ᴄʜᴀᴛs…"))

        async def _deliver(tid):
            if src and copy_mode:
                await src.copy(tid)
            elif src:
                await bot.forward_messages(tid, message.chat.id, src.id)
            else:
                await bot.send_message(tid, clean)

        for i, tid in enumerate(targets, 1):
            try:
                await _deliver(tid)
                sent += 1
            except Exception as e:
                if type(e).__name__ == "FloodWait":
                    # Telegram rate limit: wait it out, retry once.
                    await asyncio.sleep(min(int(getattr(e, "value", 5)), 60))
                    try:
                        await _deliver(tid)
                        sent += 1
                    except Exception:
                        failed += 1
                else:
                    failed += 1
            if i % 25 == 0:
                try:
                    await status.edit_text(fx(
                        f"ʙʀᴏᴀᴅᴄᴀsᴛɪɴɢ… {i}/{len(targets)} — "
                        f"sᴇɴᴛ: {sent}, ꜰᴀɪʟᴇᴅ: {failed}"))
                except Exception:
                    pass
            await asyncio.sleep(0.05)
        try:
            await status.delete()
        except Exception:
            pass
        await message.reply_text(fx(f"ʙʀᴏᴀᴅᴄᴀsᴛ ᴅᴏɴᴇ — sᴇɴᴛ: {sent}, ꜰᴀɪʟᴇᴅ: {failed}"))

    @bot.on_message(filters.command("eval"))
    @sudo_only
    async def _eval(_, message: Message):
        code = args_of(message)
        if not code:
            await message.reply_text(fx("ᴜsᴀɢᴇ: /eval <ᴘʏᴛʜᴏɴ ᴄᴏᴅᴇ>"))
            return
        old_stdout, old_stderr = sys.stdout, sys.stderr
        buf_out, buf_err = io.StringIO(), io.StringIO()
        sys.stdout, sys.stderr = buf_out, buf_err
        try:
            env = {"bot": bot, "message": message, "asyncio": asyncio}
            try:
                result = eval(code, env)  # noqa: S307 — sudo-only by design
                if asyncio.iscoroutine(result):
                    result = await result
            except SyntaxError:
                exec(compile(code, "<eval>", "exec"), env)  # noqa: S102
                result = env.get("_", None)
            out = buf_out.getvalue() or (repr(result) if result is not None else "")
        except Exception as e:
            out = f"{type(e).__name__}: {e}"
        finally:
            sys.stdout, sys.stderr = old_stdout, old_stderr
        await message.reply_text(f"```\n{(out or 'ok')[:3500]}\n```")

    @bot.on_message(filters.command("logs"))
    @sudo_only
    async def _logs(_, message: Message):
        path = "mike.log"
        if os.path.exists(path):
            await message.reply_document(path, caption=fx("ʙᴏᴛ ʟᴏɢs"))
        else:
            await message.reply_text(fx("ɴᴏ ʟᴏɢ ꜰɪʟᴇ ʏᴇᴛ (ᴄᴏɴsᴏʟᴇ ʟᴏɢɢɪɴɢ ᴏɴʟʏ)."))

    @bot.on_message(filters.command("logger"))
    @sudo_only
    async def _logger(_, message: Message):
        state = "ᴏɴ" if config.LOG_GROUP_ID else "ᴏꜰꜰ (ɴᴏ LOG_GROUP_ID ɪɴ .env)"
        await message.reply_text(fx(f"ʟᴏɢɢᴇʀ: {state}"))

    @bot.on_message(filters.command("restart"))
    @sudo_only
    async def _restart(_, message: Message):
        await message.reply_text(fx("ʀᴇsᴛᴀʀᴛɪɴɢ…"))
        os.execv(sys.executable, [sys.executable] + sys.argv)

    @bot.on_message(filters.command("activevc"))
    @sudo_only
    async def _activevc(_, message: Message):
        chats = queues.active_chats()
        await message.reply_text(fx(f"ᴀᴄᴛɪᴠᴇ ᴠᴄs: {len(chats)}")
                                 + (": " + ", ".join(map(str, chats)) if chats else ""))

    @bot.on_message(filters.command("ac"))
    @sudo_only
    async def _ac(_, message: Message):
        chats = queues.active_chats()
        lines = [fx("ᴀᴄᴛɪᴠᴇ ᴄʜᴀᴛs:")]
        for cid in chats:
            st = queues.state(cid)
            lines.append(f"`{cid}` — {st.current.title if st.current else '-'}")
        await message.reply_text("\n".join(lines) if len(lines) > 1
                                 else fx("ɴᴏ ᴀᴄᴛɪᴠᴇ ᴠᴄs."))

    # --- join requests ------------------------------------------------------
    @bot.on_chat_join_request()
    async def _join_request(_, request: ChatJoinRequest):
        chat_id = request.chat.id
        entry = f"{request.from_user.id} ({request.from_user.first_name})"
        _join_log.setdefault(chat_id, []).append(entry)
        if chat_id in _autoapprove:
            try:
                await bot.approve_chat_join_request(chat_id, request.from_user.id)
            except Exception:
                pass

    @bot.on_message(filters.command("autoapprove") & filters.group)
    async def _autoapprove_cmd(_, message: Message):
        from ..helpers import is_admin
        if not await is_admin(bot, message.chat.id, message.from_user.id):
            return
        arg = args_of(message).strip().lower()
        if arg == "off":
            _autoapprove.discard(message.chat.id)
            await message.reply_text(fx("ᴀᴜᴛᴏ-ᴀᴘᴘʀᴏᴠᴇ ᴏꜰꜰ."))
        else:
            _autoapprove.add(message.chat.id)
            await message.reply_text(fx("ᴀᴜᴛᴏ-ᴀᴘᴘʀᴏᴠᴇ ᴏɴ ꜰᴏʀ ᴊᴏɪɴ ʀᴇǫᴜᴇsᴛs."))

    @bot.on_message(filters.command("requestlog") & filters.group)
    async def _requestlog(_, message: Message):
        entries = _join_log.get(message.chat.id, [])
        await message.reply_text(fx("ʀᴇᴄᴇɴᴛ ᴊᴏɪɴ ʀᴇǫᴜᴇsᴛs:\n") + "\n".join(entries[-20:])
                                 if entries else fx("ɴᴏ ᴊᴏɪɴ ʀᴇǫᴜᴇsᴛs sᴇᴇɴ ʏᴇᴛ."))

    async def _bulk_join(message: Message, approve: bool):
        from ..helpers import is_admin
        if not await is_admin(bot, message.chat.id, message.from_user.id):
            return
        # Telegram has no list-pending API for bots; act on logged requests.
        entries = _join_log.get(message.chat.id, [])
        done = 0
        for entry in entries:
            uid = int(entry.split(" ")[0])
            try:
                if approve:
                    await bot.approve_chat_join_request(message.chat.id, uid)
                else:
                    await bot.decline_chat_join_request(message.chat.id, uid)
                done += 1
            except Exception:
                pass
        _join_log[message.chat.id] = []
        verb = "ᴀᴘᴘʀᴏᴠᴇᴅ" if approve else "ʀᴇᴊᴇᴄᴛᴇᴅ"
        await message.reply_text(fx(f"{verb} {done} ᴘᴇɴᴅɪɴɢ ʀᴇǫᴜᴇsᴛs."))

    @bot.on_message(filters.command("accept_all") & filters.group)
    async def _accept_all(_, message: Message):
        await _bulk_join(message, True)

    @bot.on_message(filters.command("reject_all") & filters.group)
    async def _reject_all(_, message: Message):
        await _bulk_join(message, False)
