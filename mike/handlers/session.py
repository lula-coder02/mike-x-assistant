# Mike X Assistant — built by Lula Coder
"""Assistant string-session management from inside the bot (owner only).

/setstring    — DM only. A login wizard, no ready-made string needed:
                the bot asks for the assistant account's phone number,
                sends the Telegram login code itself, asks for the
                code, then for the two-step password if the account
                has one — and on success it creates the string
                session, saves it to the bot's database (its durable
                home — startup reads it back from there, ahead of
                any env value, so this works on hosts like Railway
                where files and variables are out of the bot's
                reach; a session-file copy is written alongside) and
                restarts with the new assistant. Pasting a
                ready-made string session at the
                number step also works (it is checked, then saved).
                Every message the owner sends during the wizard
                (number, code, password, string) is deleted at once —
                those are login keys and must not sit in the chat.
/delstring    — delete the saved string session (database, session
                file and .env) and restart the bot without the
                assistant.
/stringstatus — is a string saved, where from, and is the
                assistant running?
"""
import asyncio
import logging
import os
import re
import sys
from pathlib import Path

from pyrogram import Client, filters
from pyrogram.errors import (FloodWait, PasswordHashInvalid,
                             PhoneCodeExpired, PhoneCodeInvalid,
                             PhoneNumberInvalid, SessionPasswordNeeded)
from pyrogram.types import Message

from .. import config, db
from ..font import fx

log = logging.getLogger("mike.session")

_flows: dict[int, dict] = {}  # owner id -> {step, client, phone, hash}


def _env_path() -> Path:
    """The .env file the bot itself loaded — found the same way
    config.py's load_dotenv() found it. The string no longer lives
    there (see _session_file), but /delstring still clears a stale
    STRING_SESSION line from it and _string_source checks it, so the
    path has to be the exact one the bot read."""
    try:
        from dotenv import find_dotenv

        found = find_dotenv()
        if found:
            return Path(found)
    except Exception:
        pass
    here = Path(__file__).resolve()
    candidates = [here.parents[2] / ".env",   # project root
                  here.parents[1] / ".env",   # mike/ folder
                  Path.cwd() / ".env"]
    for p in candidates:
        if p.exists():
            return p
    return candidates[0]


def _session_file() -> Path:
    """The separate file the assistant string lives in now
    (config.SESSION_FILE). Falls back to the project-root default
    if an older config.py without SESSION_FILE is still around."""
    raw = getattr(config, "SESSION_FILE", "") or ""
    if raw:
        return Path(raw)
    return Path(__file__).resolve().parents[2] / "assistant_session.txt"


def _save_string_session_file(value: str):
    """Save the string to the session file; empty value removes it."""
    path = _session_file()
    if value:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(value.strip() + "\n", encoding="utf-8")
        log.info("STRING_SESSION saved to %s", path)
    else:
        try:
            path.unlink()
            log.info("STRING_SESSION file removed: %s", path)
        except FileNotFoundError:
            pass


async def _save_string_session(value: str):
    """Persist the string: the database is its durable home (that
    is what makes the wizard work on any host — no file or hosting
    variable has to survive a redeploy), and the session file is
    written alongside as a local extra."""
    try:
        await db.set_session_string(value)
    except Exception as e:
        log.warning("session string db save failed: %s", e)
    _save_string_session_file(value)


def _clear_env_string():
    """Remove the STRING_SESSION line from .env, if there is one —
    the old home of the string, cleared so a stale value there can
    never quietly come back once the file is gone."""
    path = _env_path()
    if not path.exists():
        return
    lines = path.read_text(encoding="utf-8").splitlines()
    out = [ln for ln in lines
           if not ln.strip().startswith("STRING_SESSION=")]
    if len(out) != len(lines):
        path.write_text("\n".join(out) + "\n", encoding="utf-8")
        log.info("STRING_SESSION line removed from %s", path)


def _string_source() -> str:
    """Where the currently loaded string came from, in plain words:
    'session file', 'database', '.env file', 'hosting variable' or
    'none'. config/app know file, database and env; the .env split
    is done by looking at the .env file itself — a value that is in
    no known place can only be a real environment variable set by
    the host."""
    if not config.STRING_SESSION:
        return "none"
    if getattr(config, "SESSION_SOURCE", "") == "file":
        return "session file"
    if getattr(config, "SESSION_SOURCE", "") == "database":
        return "database"
    try:
        path = _env_path()
        if path.exists():
            for ln in path.read_text(encoding="utf-8").splitlines():
                if ln.strip().startswith("STRING_SESSION=") \
                        and ln.split("=", 1)[1].strip():
                    return ".env file"
    except Exception:
        pass
    return "hosting variable"


async def _check_string(value: str):
    """Start a throwaway in-memory client on a pasted string.
    Returns (ok, account_name, error)."""
    test = Client("mike_string_check", api_id=config.API_ID,
                  api_hash=config.API_HASH, session_string=value,
                  in_memory=True, proxy=config.PROXY)
    try:
        await asyncio.wait_for(test.start(), timeout=40)
        me = await test.get_me()
        name = me.first_name or str(me.id)
        await test.stop()
        return True, name, ""
    except Exception as e:
        try:
            await test.stop()
        except Exception:
            pass
        return False, "", str(e)


def _restart():
    os.execv(sys.executable, [sys.executable] + sys.argv)


def _is_owner(message: Message) -> bool:
    return (message.from_user is not None
            and message.from_user.id == config.OWNER_ID)


async def _drop_flow(uid: int):
    flow = _flows.pop(uid, None)
    if flow and flow.get("client") is not None:
        try:
            await flow["client"].disconnect()
        except Exception:
            pass


async def _finish(login_client, chat_id: int, bot, string: str,
                  name: str):
    """Save the ready string and restart on the new assistant."""
    if login_client is not None:
        try:
            await login_client.disconnect()
        except Exception:
            pass
    await _save_string_session(string)
    await bot.send_message(
        chat_id,
        fx(f"logged in as {name}. string session saved — restarting, "
           "the assistant will be back on the new account."))
    _restart()


def register(bot):
    @bot.on_message(filters.command("stringstatus"))
    async def _status(_, message: Message):
        if not _is_owner(message):
            await message.reply_text(
                fx("only my owner can check this."))
            return
        saved = bool(config.STRING_SESSION)
        alive = bool(getattr(config, "ASSISTANT_ALIVE", False))
        state = (f"saved (from {_string_source()})" if saved
                 else "not set")
        await message.reply_text(
            fx(f"string session: {state}\n")
            + fx(f"assistant: {'running' if alive else 'not running'}"))

    @bot.on_message(filters.command("delstring"))
    async def _delstring(_, message: Message):
        if not _is_owner(message):
            await message.reply_text(
                fx("only my owner can delete the string session."))
            return
        if not config.STRING_SESSION:
            await message.reply_text(
                fx("no string session is saved right now."))
            return
        if _string_source() == "hosting variable":
            # The string lives in the host's Variables (e.g.
            # Railway) — the bot cannot reach the host's settings.
            # Say so plainly instead of pretending a delete
            # happened, and point at the working override.
            await message.reply_text(
                fx("this string session is coming from the hosting "
                   "variables, which i cannot edit — delete the "
                   "STRING_SESSION variable in the host's settings, "
                   "or just run ") + "<code>/setstring</code>"
                + fx(" and the new string i save will override it. "
                     "nothing was changed."))
            return
        await _save_string_session("")
        _clear_env_string()
        await message.reply_text(
            fx("string session deleted. restarting without the "
               "assistant — set a new one any time with ")
            + "<code>/setstring</code>" + fx(" in my dm."))
        _restart()

    @bot.on_message(filters.private & filters.command("setstring"))
    async def _setstring(_, message: Message):
        if not _is_owner(message):
            await message.reply_text(
                fx("only my owner can set the string session."))
            return
        await _drop_flow(message.from_user.id)
        _flows[message.from_user.id] = {"step": "phone", "client": None,
                                        "phone": "", "hash": ""}
        await message.reply_text(
            fx("assistant login — send the phone number of the "
               "assistant account, with country code (like "
               "+919876543210). i will send the login code myself, "
               "then ask you for the code, and for the two-step "
               "password if the account has one.\n")
            + fx("or paste a ready-made string session instead. "
                 "send ") + "<code>/cancel</code>" + fx(" to stop."))

    # Wizard input: the owner's DM texts while /setstring is armed.
    # group=8: before the attack panel input (group=9); when no flow
    # is armed this returns silently and everything else runs as usual.
    @bot.on_message(filters.private & filters.text, group=8)
    async def _wizard(client, message: Message):
        uid = message.from_user.id if message.from_user else None
        if uid is None or uid not in _flows:
            return
        text = (message.text or "").strip()
        if text == "/cancel":
            await _drop_flow(uid)
            await message.reply_text(
                fx("cancelled — nothing was changed."))
            await message.stop_propagation()
            return
        if text.startswith("/"):
            return  # some other command — let it run, flow stays armed
        flow = _flows[uid]
        # Number / code / password / string are login keys: delete
        # the owner's message at once, reply with fresh messages.
        try:
            await message.delete()
        except Exception:
            pass
        chat_id = message.chat.id

        async def say(body: str):
            await client.send_message(chat_id, body)

        if flow["step"] == "phone":
            if len(text) > 100 and " " not in text:
                # A pasted ready-made string session.
                await _drop_flow(uid)
                await say(fx("checking the string…"))
                ok, name, err = await _check_string(text)
                if not ok:
                    log.warning("pasted string check failed: %s", err)
                    await say(fx("this string did not work — nothing "
                                 "was saved. telegram said: ")
                              + err[:200])
                    await message.stop_propagation()
                    return
                await _finish(None, chat_id, client, text, name)
                return
            phone = text.replace(" ", "")
            if not re.fullmatch(r"\+\d{7,15}", phone):
                await say(fx("that is not a valid number — send it "
                             "with country code, like +919876543210, "
                             "or send ") + "<code>/cancel</code>"
                          + fx(" to stop."))
                await message.stop_propagation()
                return
            login = Client("mike_login", api_id=config.API_ID,
                           api_hash=config.API_HASH, in_memory=True,
                           proxy=config.PROXY)
            try:
                await login.connect()
                sent = await login.send_code(phone)
            except PhoneNumberInvalid:
                await _drop_flow(uid)
                try:
                    await login.disconnect()
                except Exception:
                    pass
                await say(fx("telegram says this number is invalid — "
                             "nothing was saved. run ")
                          + "<code>/setstring</code>"
                          + fx(" again with the right number."))
                await message.stop_propagation()
                return
            except FloodWait as e:
                await _drop_flow(uid)
                try:
                    await login.disconnect()
                except Exception:
                    pass
                await say(fx(f"telegram flood-wait: try again after "
                             f"{e.value} seconds. nothing was saved."))
                await message.stop_propagation()
                return
            except Exception as e:
                await _drop_flow(uid)
                try:
                    await login.disconnect()
                except Exception:
                    pass
                log.warning("send_code failed: %s", e)
                await say(fx("could not send the code — nothing was "
                             "saved. telegram said: ") + str(e)[:200])
                await message.stop_propagation()
                return
            flow.update(step="code", client=login, phone=phone,
                        hash=sent.phone_code_hash)
            await say(fx("code sent to ") + phone
                      + fx(" — now send the login code you received "
                           "in telegram."))
            await message.stop_propagation()
            return

        if flow["step"] == "code":
            code = re.sub(r"\D", "", text)
            login = flow["client"]
            try:
                await login.sign_in(flow["phone"], flow["hash"], code)
            except SessionPasswordNeeded:
                flow["step"] = "password"
                await say(fx("this account has two-step verification "
                             "— send its password now."))
                await message.stop_propagation()
                return
            except PhoneCodeInvalid:
                await say(fx("wrong code — send the correct code "
                             "again, or ") + "<code>/cancel</code>"
                          + fx(" to stop."))
                await message.stop_propagation()
                return
            except PhoneCodeExpired:
                await _drop_flow(uid)
                await say(fx("the code expired — run ")
                          + "<code>/setstring</code>"
                          + fx(" to start again."))
                await message.stop_propagation()
                return
            except Exception as e:
                await _drop_flow(uid)
                log.warning("sign_in failed: %s", e)
                await say(fx("login failed — nothing was saved. "
                             "telegram said: ") + str(e)[:200])
                await message.stop_propagation()
                return
            me = await login.get_me()
            string = await login.export_session_string()
            await _drop_flow(uid)
            await _finish(login, chat_id, client, string,
                          me.first_name or str(me.id))
            return

        if flow["step"] == "password":
            login = flow["client"]
            try:
                await login.check_password(text)
            except PasswordHashInvalid:
                await say(fx("wrong password — send the correct "
                             "password again, or ")
                          + "<code>/cancel</code>" + fx(" to stop."))
                await message.stop_propagation()
                return
            except Exception as e:
                await _drop_flow(uid)
                log.warning("check_password failed: %s", e)
                await say(fx("login failed — nothing was saved. "
                             "telegram said: ") + str(e)[:200])
                await message.stop_propagation()
                return
            me = await login.get_me()
            string = await login.export_session_string()
            await _drop_flow(uid)
            await _finish(login, chat_id, client, string,
                          me.first_name or str(me.id))
            return
