# Mike X Assistant — built by Lula Coder
"""Start / help screens for Mike X Assistant."""
from pyrogram import filters
from pyrogram.types import CallbackQuery, Message

from .. import config
from ..commands import ALL_COMMANDS
from ..font import fx
from ..keyboards import DANGER, PRIMARY, SUCCESS, btn, markup
from ..photos import next_photo

HELP_CATEGORIES = {
    "play": ("ᴘʟᴀʏ", "/play /vplay /pause /resume /skip /stop /queue /player "
                       "/shuffle /loop /seek /seekback /speed /playmode /channelplay"),
    "admins": ("ᴀᴅᴍɪɴs", "/ban /unban /kick /mute /unmute /promote /demote "
                          "/del /purge /zombies /adminlist /report /reload"),
    "auth": ("ᴀᴜᴛʜ", "/auth /unauth — allow a user to use music admin commands"),
    "blacklist": ("ʙʟᴀᴄᴋʟɪsᴛ", "/blacklist /unblacklist — block a user from the bot in this chat"),
    "language": ("ʟᴀɴɢᴜᴀɢᴇ", "/lang <en|hi> — set the chat language"),
    "ping": ("ᴘɪɴɢ", "/ping /alive — speed and uptime"),
    "queue": ("ǫᴜᴇᴜᴇ", "/queue /player — see what is playing and what is next"),
    "stats": ("sᴛᴀᴛs", "/stats — bot statistics"),
    "sudoers": ("sᴜᴅᴏᴇʀs", "/sudolist /addsudo /rmsudo /broadcast /eval /logs "
                            "/logger /restart /activevc /ac"),
    "joinreq": ("ᴊᴏɪɴ ʀᴇǫ", "/autoapprove /accept_all /reject_all /requestlog — "
                             "join request tools"),
    "filters": ("ꜰɪʟᴛᴇʀs", "/filter <trigger> <reply> — keyword auto-replies, "
                             "rose style: quoted triggers, (a, b) lists, exact:/prefix:, "
                             "fillings {first} {mention}, buttons, random %%% answers; "
                             "/filters list, /stop <trigger>, /stopall"),
    "image": ("ɪᴍᴀɢᴇ", "/img <prompt> /imagine <prompt> /generate <prompt> — "
                        "generate an image with ai"),
    "fun": ("ꜰᴜɴ", "/runs /roll /toss /insult /yes /no /shrug /decide /react "
                    "/shout /weebify /slap /punch /kick /hug /kiss /dance /couples /ship /q /st "
                    "/tiny /stickerid /sg /tts /tr /afk"),
    "tags": ("ᴛᴀɢs", "/rtag /gntag /gmtag /utag /admintag /vctag /greet_tag "
                      "and assistant variants"),
}


def start_keyboard(bot_username: str):
    return markup([
        [btn(fx("+ ᴀᴅᴅ ᴍᴇ ɪɴ ʏᴏᴜʀ ɢʀᴏᴜᴘ +"),
             url=f"https://t.me/{bot_username}?startgroup=true", style=PRIMARY)],
        [btn(fx("ᴅᴇᴠᴇʟᴏᴘᴇʀ"), url=config.DEVELOPER_URL, style=SUCCESS),
         btn(fx("ᴏᴡɴᴇʀ"), url=config.OWNER_URL, style=DANGER)],
        [btn(fx("ʜᴇʟᴘ ᴀɴᴅ ᴄᴏᴍᴍᴀɴᴅs"), callback_data="mike:help", style=PRIMARY)],
        [btn(fx("ʟᴀɴɢᴜᴀɢᴇ"), callback_data="mike:lang", style=DANGER),
         btn(fx("sᴜᴘᴘᴏʀᴛ"), url=config.SUPPORT_URL, style=SUCCESS)],
    ])


def help_keyboard():
    rows, row = [], []
    for key, (label, _txt) in HELP_CATEGORIES.items():
        row.append(btn(label, callback_data=f"mike:help:{key}", style=PRIMARY))
        if len(row) == 3:
            rows.append(row)
            row = []
    if row:
        rows.append(row)
    rows.append([btn(fx("ʙᴀᴄᴋ"), callback_data="mike:start", style=DANGER)])
    return markup(rows)


def start_text(user_name: str) -> str:
    # Blockquote ONLY on the first greeting line (house rule).
    return (
        f"> {fx('ʜᴇʏ')} {user_name}, {fx('ᴡᴇʟᴄᴏᴍᴇ ᴛᴏ')} **{fx('ᴍɪᴋᴇ x ᴀssɪsᴛᴀɴᴛ')}**\n\n"
        + fx("ᴀ ꜰᴀsᴛ ᴀɴᴅ sᴍᴏᴏᴛʜ ᴛᴇʟᴇɢʀᴀᴍ ᴍᴜsɪᴄ + ᴀssɪsᴛᴀɴᴛ ʙᴏᴛ.\n"
             "ʜɪɢʜ-ǫᴜᴀʟɪᴛʏ ᴠᴏɪᴄᴇ ᴄʜᴀᴛ ᴘʟᴀʏʙᴀᴄᴋ, ɢʀᴏᴜᴘ ᴀᴅᴍɪɴ ᴛᴏᴏʟs, "
             "ᴛᴀɢ ᴛᴏᴏʟs, ꜰᴜɴ ᴄᴏᴍᴍᴀɴᴅs ᴀɴᴅ ᴀɪ ɪᴍᴀɢᴇs — ᴀʟʟ ɪɴ ᴏɴᴇ ᴘʟᴀᴄᴇ.\n\n"
             "ᴀᴅᴅ ᴍᴇ ᴛᴏ ᴀ ɢʀᴏᴜᴘ ᴀɴᴅ ᴍᴀᴋᴇ ᴍᴇ ᴀɴ ᴀᴅᴍɪɴ ᴛʜᴇʀᴇ — "
             "ɪ ɴᴇᴇᴅ ᴀᴅᴍɪɴ ᴘᴇʀᴍɪssɪᴏɴ ɪɴ ᴛʜᴇ ɢʀᴏᴜᴘ ᴛᴏ ᴡᴏʀᴋ.\n"
             "ᴛᴀᴘ ʜᴇʟᴘ ᴛᴏ sᴇᴇ ᴀʟʟ ᴄᴏᴍᴍᴀɴᴅs.")
    )


def register(bot):
    # The bot never works inside channels: swallow every channel
    # post before any handler can see it (group -3, before all).
    @bot.on_message(filters.channel, group=-3)
    async def _ignore_channel(_, message: Message):
        await message.stop_propagation()

    # Global force-join gate: runs before every other handler
    # (group -2). Any command from a user who has not joined the main
    # channel gets the photo join prompt and goes no further — /slap,
    # /play, /filter, everything.
    @bot.on_message(filters.regex(r"^/[a-zA-Z]")
                    & (filters.group | filters.private), group=-2)
    async def _force_join_gate(client, message: Message):
        from ..helpers import force_join_gate

        if not await force_join_gate(client, message):
            await message.stop_propagation()

    # Try Again button under the join prompt: fresh membership check,
    # no cache — the moment it passes, the prompt turns into a
    # confirmation and commands start working.
    @bot.on_callback_query(filters.regex(r"^forcejoin:check$"))
    async def _force_join_check(client, query: CallbackQuery):
        from ..helpers import channel_member

        user = query.from_user
        joined = False
        if user is not None:
            try:
                joined = await channel_member(client, user.id, fresh=True)
            except Exception:
                joined = False
        if joined:
            await query.answer(fx("ᴊᴏɪɴᴇᴅ! ᴀʙ ᴄᴏᴍᴍᴀɴᴅ ᴄʜᴀʟᴀᴏ."))
            done = fx("ᴊᴏɪɴᴇᴅ! ᴀʙ ᴛᴜᴍ ʙᴏᴛ ᴋᴇ sᴀᴀʀᴇ ᴄᴏᴍᴍᴀɴᴅs "
                      "ᴜsᴇ ᴋᴀʀ sᴀᴋᴛᴇ ʜᴏ.")
            try:
                await query.message.edit_caption(done)
            except Exception:
                try:
                    await query.message.edit_text(done)
                except Exception:
                    pass
        else:
            await query.answer(
                fx("ᴀʙʜɪ ʙʜɪ ᴊᴏɪɴ ɴᴀʜɪ ᴅɪᴋʜ ʀᴀʜᴀ — ᴘᴇʜʟᴇ ᴄʜᴀɴɴᴇʟ "
                   "ᴊᴏɪɴ ᴋᴀʀᴏ, ᴘʜɪʀ ᴛʀʏ ᴀɢᴀɪɴ ᴅᴀʙᴀᴏ."),
                show_alert=True)

    @bot.on_message(filters.command("start"))
    async def _start(_, message: Message):
        uname = bot.me.username if bot.me else config.BOT_USERNAME
        photo = next_photo()
        text = start_text(message.from_user.first_name if message.from_user else "friend")
        kb = start_keyboard(uname)
        if photo:
            await message.reply_photo(photo, caption=text, reply_markup=kb)
        else:
            await message.reply_text(text, reply_markup=kb)

    @bot.on_message(filters.command("help"))
    async def _help(_, message: Message):
        await message.reply_text(
            fx("ᴄʟɪᴄᴋ ᴛʜᴇ ʙᴜᴛᴛᴏɴs ʙᴇʟᴏᴡ ᴛᴏ ɢᴇᴛ ɪɴꜰᴏʀᴍᴀᴛɪᴏɴ ᴀʙᴏᴜᴛ ᴍʏ "
               "ᴄᴏᴍᴍᴀɴᴅs. ᴀʟʟ ᴄᴏᴍᴍᴀɴᴅs ᴄᴀɴ ʙᴇ ᴜsᴇᴅ ᴡɪᴛʜ /"),
            reply_markup=help_keyboard())

    @bot.on_message(filters.command("all_cmds"))
    async def _all(_, message: Message):
        listing = " ".join("/" + c for c in ALL_COMMANDS)
        await message.reply_text(fx("ᴀʟʟ ᴄᴏᴍᴍᴀɴᴅs:\n") + listing)

    @bot.on_message(filters.command("bug"))
    async def _bug(_, message: Message):
        await message.reply_text(
            fx("ꜰᴏᴜɴᴅ ᴀ ʙᴜɢ? ʀᴇᴘᴏʀᴛ ɪᴛ ɪɴ ᴏᴜʀ sᴜᴘᴘᴏʀᴛ ᴄʜᴀɴɴᴇʟ ᴡɪᴛʜ "
               "ᴀ sᴄʀᴇᴇɴsʜᴏᴛ ᴀɴᴅ ᴛʜᴇ ᴄᴏᴍᴍᴀɴᴅ ʏᴏᴜ ᴜsᴇᴅ."),
            reply_markup=markup([[btn(fx("sᴜᴘᴘᴏʀᴛ"), url=config.SUPPORT_URL,
                                       style=SUCCESS)]]))

    @bot.on_callback_query(filters.regex(r"^mike:(start|help|lang)$"))
    async def _nav(_, query: CallbackQuery):
        action = query.data.split(":")[1]
        if action == "start":
            uname = bot.me.username if bot.me else config.BOT_USERNAME
            try:
                await query.message.edit_caption(
                    start_text(query.from_user.first_name),
                    reply_markup=start_keyboard(uname))
            except Exception:
                await query.message.edit_text(
                    start_text(query.from_user.first_name),
                    reply_markup=start_keyboard(uname))
        elif action == "help":
            try:
                await query.message.edit_caption(
                    fx("ᴄʟɪᴄᴋ ᴀ ʙᴜᴛᴛᴏɴ ᴛᴏ sᴇᴇ ᴛʜᴏsᴇ ᴄᴏᴍᴍᴀɴᴅs."),
                    reply_markup=help_keyboard())
            except Exception:
                await query.message.edit_text(
                    fx("ᴄʟɪᴄᴋ ᴀ ʙᴜᴛᴛᴏɴ ᴛᴏ sᴇᴇ ᴛʜᴏsᴇ ᴄᴏᴍᴍᴀɴᴅs."),
                    reply_markup=help_keyboard())
        else:
            await query.answer(fx("ʟᴀɴɢᴜᴀɢᴇ: ᴜsᴇ /lang ᴇɴ ᴏʀ /lang ʜɪ ɪɴ ᴛʜᴇ ɢʀᴏᴜᴘ"),
                                 show_alert=True)
            return
        await query.answer()

    @bot.on_callback_query(filters.regex(r"^mike:help:"))
    async def _cat(_, query: CallbackQuery):
        key = query.data.split(":")[-1]
        label, txt = HELP_CATEGORIES.get(key, ("", ""))
        kb = markup([
            [btn(fx("ʙᴀᴄᴋ"), callback_data="mike:help", style=DANGER),
             btn(fx("ᴄʟᴏsᴇ"), callback_data="mike:close", style=PRIMARY)],
        ])
        body = f"**{label}**\n\n" + fx(txt)
        try:
            await query.message.edit_caption(body, reply_markup=kb)
        except Exception:
            await query.message.edit_text(body, reply_markup=kb)
        await query.answer()

    @bot.on_callback_query(filters.regex(r"^mike:close$"))
    async def _close(_, query: CallbackQuery):
        try:
            await query.message.delete()
        except Exception:
            await query.answer()
