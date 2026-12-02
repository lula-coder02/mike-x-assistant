# Mike X Assistant — built by Lula Coder
"""Group admin commands for Mike X Assistant."""
import asyncio
import logging
from datetime import datetime, timedelta, timezone

from pyrogram import filters
from pyrogram.enums import ChatMemberStatus, ChatMembersFilter
from pyrogram.errors import RPCError
from pyrogram.types import ChatPermissions, ChatPrivileges, Message

from .. import config, db
from ..font import fx
from ..helpers import args_of, is_admin, mention, resolve_target

log = logging.getLogger("mike.admin")


def register(bot):
    async def gate(message: Message) -> bool:
        if message.from_user and await is_admin(bot, message.chat.id,
                                                 message.from_user.id):
            return True
        await message.reply_text(fx("ᴛʜɪs ᴄᴏᴍᴍᴀɴᴅ ɪs ꜰᴏʀ ɢʀᴏᴜᴘ ᴀᴅᴍɪɴs ᴏɴʟʏ."))
        return False

    async def target_or_reply(message: Message, usage: str):
        user = await resolve_target(bot, message)
        if user is None:
            await message.reply_text(fx(usage))
            return None
        return user

    async def act(message: Message, fn, ok_text: str):
        """Run a moderation action; on a Telegram refusal (target is an
        admin/owner, or the bot lacks the right) reply with a clear
        message instead of crashing the handler."""
        try:
            await fn()
        except RPCError as e:
            log.warning("moderation action failed in %s: %s",
                        message.chat.id, e)
            if "ADMIN" in str(e) or "admin" in str(e).lower():
                await message.reply_text(fx(
                    "ᴄᴏᴜʟᴅ ɴᴏᴛ ᴅᴏ ᴛʜᴀᴛ — ᴛʜᴀᴛ ᴜsᴇʀ ɪs ᴀɴ ᴀᴅᴍɪɴ "
                    "ᴏʀ ᴀʙᴏᴠᴇ ᴍᴇ ɪɴ ᴛʜɪs ɢʀᴏᴜᴘ."))
            else:
                await message.reply_text(fx(f"ᴄᴏᴜʟᴅ ɴᴏᴛ ᴅᴏ ᴛʜᴀᴛ: {e}"))
            return
        await message.reply_text(ok_text)

    @bot.on_message(filters.command("ban") & filters.group)
    async def _ban(_, message: Message):
        if not await gate(message):
            return
        user = await target_or_reply(message, "ᴜsᴀɢᴇ: ʀᴇᴘʟʏ ᴛᴏ ᴀ ᴜsᴇʀ ᴏʀ /ban @ᴜsᴇʀɴᴀᴍᴇ")
        if user:
            await act(message,
                      lambda: bot.ban_chat_member(message.chat.id, user.id),
                      fx("ʙᴀɴɴᴇᴅ: ") + mention(user))

    @bot.on_message(filters.command("unban") & filters.group)
    async def _unban(_, message: Message):
        if not await gate(message):
            return
        user = await target_or_reply(message, "ᴜsᴀɢᴇ: ʀᴇᴘʟʏ ᴛᴏ ᴀ ᴜsᴇʀ ᴏʀ /unban @ᴜsᴇʀɴᴀᴍᴇ")
        if user:
            await act(message,
                      lambda: bot.unban_chat_member(message.chat.id, user.id),
                      fx("ᴜɴʙᴀɴɴᴇᴅ: ") + mention(user))

    @bot.on_message(filters.command("kick") & filters.group)
    async def _kick(_, message: Message):
        if not await gate(message):
            return
        user = await target_or_reply(message, "ᴜsᴀɢᴇ: ʀᴇᴘʟʏ ᴛᴏ ᴀ ᴜsᴇʀ ᴏʀ /kick @ᴜsᴇʀɴᴀᴍᴇ")
        if user:
            async def _do_kick():
                await bot.ban_chat_member(message.chat.id, user.id)
                await bot.unban_chat_member(message.chat.id, user.id)
            await act(message, _do_kick,
                      fx("ᴋɪᴄᴋᴇᴅ: ") + mention(user))

    @bot.on_message(filters.command("mute") & filters.group)
    async def _mute(_, message: Message):
        if not await gate(message):
            return
        user = await target_or_reply(message, "ᴜsᴀɢᴇ: ʀᴇᴘʟʏ ᴛᴏ ᴀ ᴜsᴇʀ ᴏʀ /mute @ᴜsᴇʀɴᴀᴍᴇ [ᴍɪɴᴜᴛᴇs]")
        if not user:
            return
        parts = (message.text or "").split()
        minutes = 0
        for p in parts[1:]:
            if p.isdigit():
                minutes = int(p)
        until = (datetime.now(timezone.utc) + timedelta(minutes=minutes)) if minutes else None
        extra = fx(f" ꜰᴏʀ {minutes} ᴍɪɴ") if minutes else ""
        await act(message,
                  lambda: bot.restrict_chat_member(
                      message.chat.id, user.id,
                      ChatPermissions(can_send_messages=False),
                      until_date=until),
                  fx("ᴍᴜᴛᴇᴅ: ") + mention(user) + extra)

    @bot.on_message(filters.command("unmute") & filters.group)
    async def _unmute(_, message: Message):
        if not await gate(message):
            return
        user = await target_or_reply(message, "ᴜsᴀɢᴇ: ʀᴇᴘʟʏ ᴛᴏ ᴀ ᴜsᴇʀ ᴏʀ /unmute @ᴜsᴇʀɴᴀᴍᴇ")
        if user:
            full = ChatPermissions(
                can_send_messages=True, can_send_media_messages=True,
                can_send_other_messages=True, can_add_web_page_previews=True,
                can_send_polls=True)
            await act(message,
                      lambda: bot.restrict_chat_member(message.chat.id,
                                                       user.id, full),
                      fx("ᴜɴᴍᴜᴛᴇᴅ: ") + mention(user))

    @bot.on_message(filters.command("promote") & filters.group)
    async def _promote(_, message: Message):
        if not await gate(message):
            return
        user = await target_or_reply(message, "ᴜsᴀɢᴇ: ʀᴇᴘʟʏ ᴛᴏ ᴀ ᴜsᴇʀ ᴏʀ /promote @ᴜsᴇʀɴᴀᴍᴇ")
        if user:
            await act(message,
                      lambda: bot.promote_chat_member(
                          message.chat.id, user.id,
                          privileges=ChatPrivileges(
                              can_manage_chat=True, can_delete_messages=True,
                              can_restrict_members=True, can_pin_messages=True,
                              can_invite_users=True,
                              can_manage_video_chats=True)),
                      fx("ᴘʀᴏᴍᴏᴛᴇᴅ: ") + mention(user))

    @bot.on_message(filters.command("demote") & filters.group)
    async def _demote(_, message: Message):
        if not await gate(message):
            return
        user = await target_or_reply(message, "ᴜsᴀɢᴇ: ʀᴇᴘʟʏ ᴛᴏ ᴀ ᴜsᴇʀ ᴏʀ /demote @ᴜsᴇʀɴᴀᴍᴇ")
        if user:
            await act(message,
                      lambda: bot.promote_chat_member(
                          message.chat.id, user.id,
                          privileges=ChatPrivileges()),
                      fx("ᴅᴇᴍᴏᴛᴇᴅ: ") + mention(user))

    @bot.on_message(filters.command("del") & filters.group)
    async def _del(_, message: Message):
        if not await gate(message):
            return
        if message.reply_to_message:
            await message.reply_to_message.delete()
            try:
                await message.delete()
            except Exception:
                pass
        else:
            await message.reply_text(fx("ʀᴇᴘʟʏ ᴛᴏ ᴛʜᴇ ᴍᴇssᴀɢᴇ ʏᴏᴜ ᴡᴀɴᴛ ᴅᴇʟᴇᴛᴇᴅ."))

    @bot.on_message(filters.command("purge") & filters.group)
    async def _purge(_, message: Message):
        if not await gate(message):
            return
        if not message.reply_to_message:
            await message.reply_text(fx("ʀᴇᴘʟʏ ᴛᴏ ᴛʜᴇ ꜰɪʀsᴛ ᴍᴇssᴀɢᴇ ᴛᴏ ᴘᴜʀɢᴇ ꜰʀᴏᴍ."))
            return
        ids = list(range(message.reply_to_message.id, message.id + 1))
        deleted = 0
        for i in range(0, len(ids), 100):
            try:
                deleted += await bot.delete_messages(message.chat.id, ids[i:i + 100])
            except Exception:
                pass
        note = await bot.send_message(message.chat.id,
                                      fx(f"ᴘᴜʀɢᴇᴅ {deleted} ᴍᴇssᴀɢᴇs."))
        await asyncio.sleep(3)
        try:
            await note.delete()
        except Exception:
            pass

    @bot.on_message(filters.command("zombies") & filters.group)
    async def _zombies(_, message: Message):
        if not await gate(message):
            return
        removed = 0
        async for member in bot.get_chat_members(message.chat.id):
            if member.user and member.user.is_deleted:
                try:
                    await bot.ban_chat_member(message.chat.id, member.user.id)
                    await bot.unban_chat_member(message.chat.id, member.user.id)
                    removed += 1
                except Exception:
                    pass
        await message.reply_text(fx(f"ʀᴇᴍᴏᴠᴇᴅ {removed} ᴅᴇʟᴇᴛᴇᴅ ᴀᴄᴄᴏᴜɴᴛs."))

    @bot.on_message(filters.command("adminlist") & filters.group)
    async def _adminlist(_, message: Message):
        # Kurigram wants ChatMembersFilter here, not ChatMemberStatus
        # (the status enum crashed this command with
        # "'str' object is not callable"). The administrators pass
        # includes the group owner.
        lines = [fx("admins of this group:")]
        owner = None
        async for member in bot.get_chat_members(
                message.chat.id, filter=ChatMembersFilter.ADMINISTRATORS):
            if member.status == ChatMemberStatus.OWNER:
                owner = member.user
            else:
                lines.append("• " + mention(member.user))
        if owner:
            lines.insert(1, fx("owner: ") + mention(owner))
        await message.reply_text("\n".join(lines))

    @bot.on_message(filters.command("owner") & filters.group)
    async def _owner(_, message: Message):
        async for member in bot.get_chat_members(
                message.chat.id, filter=ChatMembersFilter.ADMINISTRATORS):
            if member.status == ChatMemberStatus.OWNER:
                await message.reply_text(
                    fx("group owner: ") + mention(member.user))
                return
        await message.reply_text(fx("could not find the group owner."))

    @bot.on_message(filters.command("report") & filters.group)
    async def _report(_, message: Message):
        """Send the report to the bot owner's DM: the reported
        message is forwarded as-is, with a card naming the
        reporter and the group. The owner answers by replying to
        either of those in the bot DM (see _owner_report_reply
        below) — the old version only tagged the group's admins
        in the group itself, so reports went nowhere."""
        reporter = message.from_user
        if reporter is None:
            return
        reported = message.reply_to_message
        reason = args_of(message)
        sent_ids = []
        try:
            if reported is not None:
                try:
                    fwd = await reported.forward(config.OWNER_ID)
                    if fwd is not None:
                        sent_ids.append(fwd.id)
                except Exception as e:
                    log.info("report forward failed: %s", e)
            lines = [fx("new report from ") + mention(reporter),
                     fx("group: ") + (message.chat.title
                                       or str(message.chat.id))]
            if reported is not None:
                cid = str(message.chat.id)
                if cid.startswith("-100"):
                    lines.append("https://t.me/c/" + cid[4:]
                                 + "/" + str(reported.id))
                if reported.text and not sent_ids:
                    lines.append(fx("message: ") + reported.text[:500])
            if reason:
                lines.append(fx("reason: ") + reason)
            lines.append(fx("reply to this message to answer "
                            "the reporter in the group."))
            card = await bot.send_message(config.OWNER_ID,
                                          "\n".join(lines))
            sent_ids.append(card.id)
        except Exception as e:
            log.warning("report to owner failed: %s", e)
            await message.reply_text(fx("could not send the report."))
            return
        data = {"chat_id": message.chat.id,
                "reporter_id": reporter.id,
                "reporter_name": reporter.first_name or "user",
                "orig_id": reported.id if reported is not None else 0}
        for mid in sent_ids:
            try:
                await db.kv_set("reportrelay", str(mid), data)
            except Exception as e:
                log.warning("report relay store failed: %s", e)
        await message.reply_text(fx("report sent to the owner."))

    @bot.on_message(filters.private
                    & filters.user(config.OWNER_ID), group=11)
    async def _owner_report_reply(_, message: Message):
        """The owner answering a report from the bot DM: whatever
        he sends as a reply to the forwarded message / report card
        is posted into the original group, tagging the reporter
        and threaded under the reported message when there is one.
        Anything that is not a reply to a stored report is left
        completely alone."""
        anchor = message.reply_to_message
        if anchor is None:
            return
        if (message.text or "").startswith("/"):
            return
        try:
            data = await db.kv_get("reportrelay", str(anchor.id))
        except Exception:
            data = None
        if not data:
            return
        chat_id = data["chat_id"]
        orig_id = data.get("orig_id") or None
        tag = (f"[{data.get('reporter_name') or 'user'}]"
               f"(tg://user?id={data['reporter_id']})")
        try:
            if message.text:
                body = tag + fx(" — owner's reply:\n") + message.text
                try:
                    await bot.send_message(
                        chat_id, body, reply_to_message_id=orig_id)
                except Exception:
                    await bot.send_message(chat_id, body)
            else:
                caption = tag + (" " + message.caption
                                 if message.caption else "")
                try:
                    copied = await message.copy(
                        chat_id, caption=caption or None,
                        reply_to_message_id=orig_id)
                except Exception:
                    copied = await message.copy(
                        chat_id, caption=caption or None)
                if not message.caption:
                    await bot.send_message(
                        chat_id, tag + fx(" — for you, from the owner"),
                        reply_to_message_id=copied.id)
        except Exception as e:
            log.warning("report reply relay failed: %s", e)
            await message.reply_text(fx("could not send that reply."))
            return
        await message.reply_text(fx("reply sent to the group."))

    @bot.on_message(filters.command("reload") & filters.group)
    async def _reload(_, message: Message):
        if await gate(message):
            # Pyrogram caches admin lists; a fresh member fetch refreshes it.
            count = await bot.get_chat_members_count(message.chat.id)
            await message.reply_text(fx(f"ᴀᴅᴍɪɴ ᴄᴀᴄʜᴇ ʀᴇʟᴏᴀᴅᴇᴅ. ᴍᴇᴍʙᴇʀs: {count}"))

    @bot.on_message(filters.command("auth") & filters.group)
    async def _auth(_, message: Message):
        if not await gate(message):
            return
        user = await target_or_reply(message, "ᴜsᴀɢᴇ: ʀᴇᴘʟʏ ᴛᴏ ᴀ ᴜsᴇʀ ᴏʀ /auth @ᴜsᴇʀɴᴀᴍᴇ")
        if user:
            await db.auth_add(message.chat.id, user.id)
            await message.reply_text(fx("ᴀᴜᴛʜ ᴀᴅᴅᴇᴅ: ") + mention(user))

    @bot.on_message(filters.command("unauth") & filters.group)
    async def _unauth(_, message: Message):
        if not await gate(message):
            return
        user = await target_or_reply(message, "ᴜsᴀɢᴇ: ʀᴇᴘʟʏ ᴛᴏ ᴀ ᴜsᴇʀ ᴏʀ /unauth @ᴜsᴇʀɴᴀᴍᴇ")
        if user:
            await db.auth_remove(message.chat.id, user.id)
            await message.reply_text(fx("ᴀᴜᴛʜ ʀᴇᴍᴏᴠᴇᴅ: ") + mention(user))

    @bot.on_message(filters.command("blacklist") & filters.group)
    async def _blacklist(_, message: Message):
        if not await gate(message):
            return
        user = await resolve_target(bot, message)
        if user is None:
            ids = await db.blacklist_list(message.chat.id)
            if not ids:
                await message.reply_text(fx("ʙʟᴀᴄᴋʟɪsᴛ ɪs ᴇᴍᴘᴛʏ."))
            else:
                await message.reply_text(fx("ʙʟᴀᴄᴋʟɪsᴛᴇᴅ ᴜsᴇʀ ɪᴅs: ")
                                         + ", ".join(map(str, ids)))
            return
        await db.blacklist_add(message.chat.id, user.id)
        await message.reply_text(fx("ʙʟᴀᴄᴋʟɪsᴛᴇᴅ: ") + mention(user))

    @bot.on_message(filters.command("unblacklist") & filters.group)
    async def _unblacklist(_, message: Message):
        if not await gate(message):
            return
        user = await target_or_reply(message, "ᴜsᴀɢᴇ: ʀᴇᴘʟʏ ᴛᴏ ᴀ ᴜsᴇʀ ᴏʀ /unblacklist @ᴜsᴇʀɴᴀᴍᴇ")
        if user:
            await db.blacklist_remove(message.chat.id, user.id)
            await message.reply_text(fx("ʀᴇᴍᴏᴠᴇᴅ ꜰʀᴏᴍ ʙʟᴀᴄᴋʟɪsᴛ: ") + mention(user))

    # Blacklisted users get their messages removed in groups.
    @bot.on_message(filters.group & ~filters.service, group=9)
    async def _blacklist_guard(_, message: Message):
        if not message.from_user:
            return
        if message.from_user.id in await db.blacklist_list(message.chat.id):
            try:
                await message.delete()
            except Exception:
                pass
