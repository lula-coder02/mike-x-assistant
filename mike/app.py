# Mike X Assistant — built by Lula Coder
"""Application assembly for Mike X Assistant.

Creates the bot client and the assistant (userbot) client, starts the
voice-chat layer on the assistant, registers all handlers and runs.
"""
import asyncio
import logging

from pyrogram import Client
from pyrogram.types import BotCommand

from . import call, config, db, notify
from .commands import DESCRIPTIONS, MENU_COMMANDS
from .font import fx
from .handlers import register_all

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(name)s | %(levelname)s | %(message)s")
log = logging.getLogger("mike.app")


def _start_health_server():
    """Tiny health endpoint for web hosts (Render / Heroku / Railway).

    These hosts assign a PORT and expect the app to answer HTTP, or
    they put it to sleep / kill it. Started only when PORT is set, so
    local and VPS runs are untouched. Stdlib only — no new dependency.
    """
    import os
    from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
    import threading

    port = int(os.getenv("PORT", "0") or 0)
    if not port:
        return

    class _Handler(BaseHTTPRequestHandler):
        def do_GET(self):
            body = b"Mike X Assistant is alive"
            self.send_response(200)
            self.send_header("Content-Type", "text/plain")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def log_message(self, *args):
            pass

    server = ThreadingHTTPServer(("0.0.0.0", port), _Handler)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    log.info("health server listening on port %s", port)


async def _set_commands(bot: Client):
    cmds = [BotCommand(c, DESCRIPTIONS.get(c, c.replace("_", " ")))
            for c in MENU_COMMANDS]
    try:
        await bot.set_bot_commands(cmds)
    except Exception as e:
        log.warning("set_bot_commands failed: %s", e)


async def _warm_peer_cache(bot: Client):
    """Cache every chat peer the bot knows before serving updates.

    A fresh session (cloud deploys, new session string) starts with
    an empty peer storage. A button press on a message sent before
    the restart then dies inside the dispatcher: parsing the
    callback must fetch that message, resolving its chat fails with
    CHAT_ID_INVALID, and the press never reaches a handler.

    Bots cannot list their dialogs (messages.GetDialogs answers
    BOT_METHOD_INVALID to bot accounts — seen live on Railway), so
    instead this walks the chat ids the bot has served before,
    which the message tracker stores in the database, and fetches
    each chat once: every get_chat stores the peer (with its
    access hash) in the session, so those lookups succeed.
    Best-effort, per chat and overall: failures are logged or
    skipped and startup continues.
    """
    try:
        chat_ids = await db.all_chats()
    except Exception as e:
        log.warning("peer cache warm-up skipped: %s", e)
        return
    warmed = 0
    for chat_id in chat_ids:
        try:
            await bot.get_chat(chat_id)
            warmed += 1
        except Exception:
            pass  # chat deleted or bot removed — nothing to warm
    log.info("peer cache warmed: %s/%s chats", warmed, len(chat_ids))


async def _apply_db_session():
    """Let a /setstring-saved string (database) take over at startup.

    Order: session file > database > env. A hosting variable cannot
    be updated by the bot and a stale one must never shadow the
    string the wizard saved; a session file, when present, is the
    owner's explicit local choice and still wins."""
    if config.SESSION_SOURCE == "file":
        return
    try:
        saved = await db.get_session_string()
    except Exception:
        return
    if saved:
        config.STRING_SESSION = saved
        config.SESSION_SOURCE = "database"
        log.info("assistant session loaded from database")


async def main():
    if not config.BOT_TOKEN or not config.API_ID or not config.API_HASH:
        raise SystemExit("BOT_TOKEN / API_ID / API_HASH missing — copy "
                         ".env.example to .env and fill them in.")

    await db.init_db()
    await _apply_db_session()

    if config.BOT_SESSION_STRING:
        # Cloud hosts with throwaway disks: no session file needed.
        bot = Client(
            "mike_x_assistant",
            api_id=config.API_ID,
            api_hash=config.API_HASH,
            session_string=config.BOT_SESSION_STRING,
            proxy=config.PROXY,
        )
    else:
        bot = Client(
            "mike_x_assistant",
            api_id=config.API_ID,
            api_hash=config.API_HASH,
            bot_token=config.BOT_TOKEN,
            proxy=config.PROXY,
        )
    _start_health_server()

    assistant = None
    if config.STRING_SESSION:
        assistant = Client(
            "mike_x_assistant_user",
            api_id=config.API_ID,
            api_hash=config.API_HASH,
            session_string=config.STRING_SESSION,
            proxy=config.PROXY,
        )
    else:
        log.warning("STRING_SESSION empty — assistant/VC streaming disabled")

    register_all(bot, assistant)

    await bot.start()
    me = await bot.get_me()
    config.BOT_USERNAME = me.username or ""
    log.info("Mike X Assistant started as @%s", me.username)
    notify.install(bot)
    await _set_commands(bot)
    await _warm_peer_cache(bot)

    config.ASSISTANT_ALIVE = False
    if assistant is not None:
        try:
            await assistant.start()
            await call.init_call(assistant)
            config.ASSISTANT_ALIVE = True
        except Exception as e:
            log.warning("assistant could not start: %s", e)

    # Owner DM on every (re)start. Until now a successful restart was
    # silent for the owner: the DM notifier only sends errors and
    # cookie alerts, and the log-group line below needs LOG_GROUP_ID
    # set — so a restart looked like nothing happened (owner report,
    # 2026-12-06). This always fires, and says whether the assistant
    # came up too. Best-effort: a failed DM must not block startup.
    try:
        await bot.send_message(
            config.OWNER_ID,
            fx("mike x assistant start ho gaya hai.\n")
            + fx("assistant: ")
            + fx("online" if config.ASSISTANT_ALIVE else "offline"))
    except Exception:
        pass

    if config.LOG_GROUP_ID:
        try:
            await bot.send_message(config.LOG_GROUP_ID,
                                   "ᴍɪᴋᴇ x ᴀssɪsᴛᴀɴᴛ sᴛᴀʀᴛᴇᴅ.")
        except Exception:
            pass

    await asyncio.Event().wait()  # run forever


def run():
    asyncio.run(main())


if __name__ == "__main__":
    run()
