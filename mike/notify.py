# Mike X Assistant — built by Lula Coder
"""Owner alerts: bot errors and YouTube-cookie expiry, delivered
to the owner's DM by the bot itself.

Installed once from app.py after the bot starts. A logging handler
on the root logger watches everything the process logs:

- any record at ERROR or above is forwarded to the owner with the
  error text in a <pre> block — the code format the owner asked
  for (2026-12-01);
- a record whose text carries the YouTube cookie failure
  signatures ("Sign in to confirm you're not a bot", "cookies are
  no longer valid", ...) raises a dedicated cookie alert, because
  that is exactly how an expired cookie file announces itself
  (Railway log, 2026-12-01) — and a dead assistant session
  (AUTH_KEY_DUPLICATED) likewise reaches the owner as an error
  instead of failing silently in groups.

Throttling keeps a failure storm from flooding the DM: the same
error repeats at most once per 10 minutes, a cookie alert at most
once per 30 minutes, and any two alerts sit at least 15 seconds
apart. Suppressed repeats are counted and mentioned on the next
alert that does go out. The handler never raises — a broken
notifier must not break the bot.
"""
import asyncio
import html
import logging
import time
import traceback

from pyrogram import enums

from . import config
from .font import fx

log = logging.getLogger("mike.notify")

_COOKIE_HINTS = (
    "sign in to confirm",
    "cookies are no longer valid",
    "cookies have likely been rotated",
    "account cookies are no longer valid",
)
_ERROR_COOLDOWN = 600      # same error again after 10 minutes
_COOKIE_COOLDOWN = 1800    # cookie alert again after 30 minutes
_MIN_GAP = 15              # seconds between any two alert messages

_bot = None
_loop = None
_last_sent = 0.0
_last_by_key: dict[str, float] = {}
_suppressed = 0


def install(bot):
    """Attach the alert handler. Call once, after bot.start()."""
    global _bot, _loop
    _bot = bot
    try:
        _loop = asyncio.get_running_loop()
    except RuntimeError:
        _loop = None
    handler = _AlertHandler()
    handler.setLevel(logging.WARNING)
    logging.getLogger().addHandler(handler)
    log.info("owner alerts installed (errors + cookie expiry -> DM)")


class _AlertHandler(logging.Handler):
    def emit(self, record):
        try:
            self._handle(record)
        except Exception:
            pass  # the notifier must never break the bot

    def _handle(self, record):
        global _suppressed
        if _bot is None or _loop is None:
            return
        msg = record.getMessage()
        low = msg.lower()
        is_cookie = any(h in low for h in _COOKIE_HINTS)
        if not is_cookie and record.levelno < logging.ERROR:
            return
        now = time.monotonic()
        if is_cookie:
            key, cooldown = "cookie", _COOKIE_COOLDOWN
        else:
            key = f"{record.name}:{msg.splitlines()[0][:120]}"
            cooldown = _ERROR_COOLDOWN
        if (now - _last_by_key.get(key, 0.0) < cooldown
                or now - _last_sent < _MIN_GAP):
            _suppressed += 1
            return
        _last_by_key[key] = now
        text = self._format(record, is_cookie)
        asyncio.run_coroutine_threadsafe(_send(text), _loop)

    @staticmethod
    def _format(record, is_cookie):
        global _suppressed
        body = record.getMessage()
        if record.exc_info and record.exc_info[0] is not None:
            body += "\n" + "".join(
                traceback.format_exception(*record.exc_info)).rstrip()
        pre = f"<pre>{html.escape(body[:3000])}</pre>"
        if is_cookie:
            head = fx("ʏᴏᴜᴛᴜʙᴇ ᴄᴏᴏᴋɪᴇs ᴇxᴘɪʀᴇ ʜᴏ ɢᴀʏɪ ʜᴀɪɴ — "
                      "ʙᴏᴛ ᴀʙ sᴀᴀᴠɴ ᴘᴀʀ ᴄʜᴀʟᴇɢᴀ. "
                      "ɴᴀʏɪ ᴄᴏᴏᴋɪᴇs ᴅᴀᴀʟɴɪ ʜᴏɴɢɪ.")
        else:
            head = fx("ʙᴏᴛ ᴇʀʀᴏʀ: ") + record.name
        extra = ""
        if _suppressed:
            extra = fx(f"\n(+{_suppressed} ᴅᴏʜʀᴀʏᴀ ᴇʀʀᴏʀ ᴅᴀʙᴀʏᴀ ɢᴀʏᴀ)")
            _suppressed = 0
        return f"{head}\n{pre}{extra}"


async def _send(text):
    global _last_sent
    _last_sent = time.monotonic()
    try:
        await _bot.send_message(config.OWNER_ID, text,
                                parse_mode=enums.ParseMode.HTML)
    except Exception:
        pass
