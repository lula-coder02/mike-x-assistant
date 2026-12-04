# Mike X Assistant — built by Lula Coder
"""Storage layer for Mike X Assistant.

Uses MongoDB (motor) when MONGO_URI is set. When it is empty the bot falls
back to process-local in-memory stores so it still starts for a smoke test;
data simply does not survive a restart in that mode.
"""
import logging

from . import config

log = logging.getLogger("mike.db")

_client = None
_db = None
_mem: dict[str, dict] = {
    "afk": {}, "blacklist": {}, "auth": {}, "sudo": {}, "protect": {},
    "playmode": {},
    "lang": {}, "chats": {}, "users": {}, "greet": {}, "couples": {},
    "dmusers": {}, "attack": {}, "filters": {}, "session": {},
    "chanjoin": {},
}


def _col(name):
    return _db[name] if _db is not None else None


async def init_db():
    global _client, _db
    if not config.MONGO_URI:
        log.warning("MONGO_URI empty — using in-memory storage (not persistent)")
        return
    try:
        from motor.motor_asyncio import AsyncIOMotorClient

        _client = AsyncIOMotorClient(config.MONGO_URI)
        _db = _client[config.MONGO_DB]
        await _db.command("ping")
        log.info("MongoDB connected: %s", config.MONGO_DB)
    except Exception as e:  # never block startup on storage
        log.warning("MongoDB unavailable (%s) — in-memory fallback", e)
        _db = None


# --- generic key/value helpers ---------------------------------------------
async def kv_set(coll: str, key, value: dict):
    c = _col(coll)
    if c is not None:
        await c.update_one({"_id": key}, {"$set": value}, upsert=True)
    else:
        _mem[coll][key] = value


async def kv_get(coll: str, key):
    c = _col(coll)
    if c is not None:
        doc = await c.find_one({"_id": key})
        return doc
    return _mem[coll].get(key)


async def kv_del(coll: str, key):
    c = _col(coll)
    if c is not None:
        await c.delete_one({"_id": key})
    else:
        _mem[coll].pop(key, None)


# --- AFK ---------------------------------------------------------------------
async def set_afk(user_id: int, reason: str):
    await kv_set("afk", user_id, {"reason": reason})


async def get_afk(user_id: int):
    doc = await kv_get("afk", user_id)
    return doc.get("reason") if doc else None


async def del_afk(user_id: int):
    await kv_del("afk", user_id)


# --- Blacklist (per chat) ------------------------------------------------------
async def blacklist_add(chat_id: int, user_id: int):
    doc = await kv_get("blacklist", chat_id) or {"users": []}
    users = set(doc.get("users", []))
    users.add(user_id)
    await kv_set("blacklist", chat_id, {"users": list(users)})


async def blacklist_remove(chat_id: int, user_id: int):
    doc = await kv_get("blacklist", chat_id) or {"users": []}
    users = set(doc.get("users", []))
    users.discard(user_id)
    await kv_set("blacklist", chat_id, {"users": list(users)})


async def blacklist_list(chat_id: int) -> list[int]:
    doc = await kv_get("blacklist", chat_id) or {}
    return list(doc.get("users", []))


# --- Auth users (per chat, may use music admin commands) ------------------------
async def auth_add(chat_id: int, user_id: int):
    doc = await kv_get("auth", chat_id) or {"users": []}
    users = set(doc.get("users", []))
    users.add(user_id)
    await kv_set("auth", chat_id, {"users": list(users)})


async def auth_remove(chat_id: int, user_id: int):
    doc = await kv_get("auth", chat_id) or {"users": []}
    users = set(doc.get("users", []))
    users.discard(user_id)
    await kv_set("auth", chat_id, {"users": list(users)})


async def auth_list(chat_id: int) -> list[int]:
    doc = await kv_get("auth", chat_id) or {}
    return list(doc.get("users", []))


# --- Sudo ----------------------------------------------------------------------
async def sudo_add(user_id: int):
    await kv_set("sudo", user_id, {"sudo": True})


async def sudo_remove(user_id: int):
    await kv_del("sudo", user_id)


async def sudo_list() -> list[int]:
    c = _col("sudo")
    if c is not None:
        return [d["_id"] async for d in c.find({})]
    return list(_mem["sudo"].keys())


async def is_sudo(user_id: int) -> bool:
    if user_id in config.SUDO_USERS:
        return True
    return await kv_get("sudo", user_id) is not None


# --- Attack protection (owner-set: these users can never be attacked) ---------
async def protect_add(user_id: int):
    await kv_set("protect", user_id, {"protect": True})


async def protect_remove(user_id: int):
    await kv_del("protect", user_id)


async def protect_list() -> list[int]:
    c = _col("protect")
    if c is not None:
        return [d["_id"] async for d in c.find({})]
    return list(_mem["protect"].keys())


async def is_protected(user_id: int) -> bool:
    return await kv_get("protect", user_id) is not None


# --- Assistant session string -------------------------------------------------
# The string lives in the database so the bot is self-sufficient on
# any host: /setstring saves here, startup reads here, and nothing
# depends on a file or a hosting variable surviving a redeploy.
async def set_session_string(value: str):
    if value:
        await kv_set("session", "assistant", {"string": value})
    else:
        await kv_del("session", "assistant")


async def get_session_string() -> str:
    doc = await kv_get("session", "assistant") or {}
    return (doc.get("string") or "").strip()


# --- Per-chat settings -----------------------------------------------------------
async def set_playmode(chat_id: int, mode: str):
    await kv_set("playmode", chat_id, {"mode": mode})


async def get_playmode(chat_id: int) -> str:
    doc = await kv_get("playmode", chat_id)
    return doc.get("mode", "direct") if doc else "direct"


async def set_lang(chat_id: int, lang: str):
    await kv_set("lang", chat_id, {"lang": lang})


async def get_lang(chat_id: int) -> str:
    doc = await kv_get("lang", chat_id)
    return doc.get("lang", "en") if doc else "en"


async def note_chat(chat_id: int, title: str = ""):
    await kv_set("chats", chat_id, {"title": title})


async def note_user(user_id: int, name: str = ""):
    await kv_set("users", user_id, {"name": name})


async def all_chats() -> list[int]:
    c = _col("chats")
    if c is not None:
        return [d["_id"] async for d in c.find({})]
    return list(_mem["chats"].keys())


async def all_users() -> list[int]:
    c = _col("users")
    if c is not None:
        return [d["_id"] async for d in c.find({})]
    return list(_mem["users"].keys())


async def _all_docs(coll: str) -> list[dict]:
    c = _col(coll)
    if c is not None:
        return [d async for d in c.find({})]
    return [{"_id": k, **v} for k, v in _mem[coll].items()]


async def all_chat_docs() -> list[dict]:
    """Every noted group/supergroup as {_id, title} docs."""
    return await _all_docs("chats")


async def note_dm_user(user_id: int, name: str = "", username: str = ""):
    """Record a user who talks to the bot in DM (private chat)."""
    await kv_set("dmusers", user_id, {"name": name, "username": username})


async def all_dm_user_docs() -> list[dict]:
    """Every noted DM user as {_id, name, username} docs."""
    return await _all_docs("dmusers")


# --- Attack settings (per user, set in DM) -----------------------------------
_ATTACK_DEFAULTS = {"msgs": [], "gap": 3, "emojis": [], "emoji_on": True,
                    "auto_del": False}


async def get_attack(user_id: int) -> dict:
    doc = await kv_get("attack", user_id) or {}
    out = dict(_ATTACK_DEFAULTS)
    out.update({k: doc[k] for k in _ATTACK_DEFAULTS if k in doc})
    return out


async def set_attack(user_id: int, settings: dict):
    await kv_set("attack", user_id,
                 {k: settings.get(k, d) for k, d in _ATTACK_DEFAULTS.items()})


async def del_attack(user_id: int):
    await kv_del("attack", user_id)


# --- Main-channel join tracking ---------------------------------------------
# Telegram never gives a bot a channel's historical subscriber list, so
# joins are recorded as they happen (see handlers/userjoin.py). A user
# who leaves is removed again, so the list always shows current members
# among the joins the bot has seen.
async def chan_join_add(user_id: int, name: str = "", username: str = ""):
    import time

    await kv_set("chanjoin", user_id,
                 {"name": name, "username": username,
                  "joined_at": int(time.time())})


async def chan_join_remove(user_id: int):
    await kv_del("chanjoin", user_id)


async def chan_join_docs() -> list[dict]:
    """Every tracked channel joiner as {_id, name, username, joined_at},
    oldest join first."""
    docs = await _all_docs("chanjoin")
    docs.sort(key=lambda d: d.get("joined_at", 0))
    return docs


# --- Daily couples pair (one pair per chat per day) -------------------------
async def get_couple(chat_id: int, day: str):
    return await kv_get("couples", f"{chat_id}:{day}")


async def set_couple(chat_id: int, day: str, pair: dict):
    await kv_set("couples", f"{chat_id}:{day}", pair)
