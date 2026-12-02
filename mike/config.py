# Mike X Assistant — built by Lula Coder
"""Configuration for Mike X Assistant, loaded from a .env file.

Everything secret comes from the environment / .env only. The repo ships
.env.example with placeholders; real values are never committed.
"""
import os

try:
    from dotenv import load_dotenv

    load_dotenv()
except Exception:  # python-dotenv missing should never crash config import
    pass


def _int(name: str, default: int = 0) -> int:
    try:
        return int(os.getenv(name, "") or default)
    except (TypeError, ValueError):
        return default


def _id_list(name: str) -> list[int]:
    raw = os.getenv(name, "") or ""
    out = []
    for part in raw.replace(",", " ").split():
        try:
            out.append(int(part))
        except ValueError:
            pass
    return out


# --- Telegram credentials -------------------------------------------------
BOT_TOKEN = os.getenv("BOT_TOKEN", "")
# Optional: run the bot client from a session string instead of a
# session file — needed on hosts with throwaway disks (Render /
# Heroku), where a fresh file login on every restart can fail.
# Generate once with make_bot_session.py.
BOT_SESSION_STRING = os.getenv("BOT_SESSION_STRING", "")
API_ID = _int("API_ID", 0)
API_HASH = os.getenv("API_HASH", "")
STRING_SESSION = os.getenv("STRING_SESSION", "")  # assistant / userbot session

# --- Assistant session file -------------------------------------------------
# The assistant string can also live in its own file, separate from
# .env — and the file wins over the STRING_SESSION env value. That
# order matters on hosts like Railway: a real environment variable
# shadows anything a bot writes into .env (load_dotenv does not
# override), so the /setstring wizard saves to this file and the bot
# reads the string back from here. The SESSION_FILE env var chooses
# the path — point it at a mounted volume on cloud hosts (e.g.
# SESSION_FILE=/data/assistant_session.txt) so the file survives
# redeploys; the default is assistant_session.txt in the project
# root. Keep that file out of git: it is a full account key.
SESSION_FILE = (os.getenv("SESSION_FILE", "") or "").strip() or os.path.join(
    os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
    "assistant_session.txt")

SESSION_SOURCE = "env" if STRING_SESSION else "none"
try:
    with open(SESSION_FILE, "r", encoding="utf-8") as _fh:
        _file_session = _fh.read().strip()
    if _file_session:
        STRING_SESSION = _file_session
        SESSION_SOURCE = "file"
except Exception:
    pass

# --- People ---------------------------------------------------------------
OWNER_ID = _int("OWNER_ID", 8747031526)
EXTRA_SUDO = _id_list("SUDO_IDS") or [5822885863]
SUDO_USERS = set([OWNER_ID, *EXTRA_SUDO])

# --- Storage ---------------------------------------------------------------
MONGO_URI = os.getenv("MONGO_URI", "")
MONGO_DB = os.getenv("MONGO_DB", "mikexassistant")
LOG_GROUP_ID = _int("LOG_GROUP_ID", 0)

# --- Force join -------------------------------------------------------------
FORCE_JOIN_CHANNEL = "Anime_Shit_main"
FORCE_JOIN_URL = f"https://t.me/{FORCE_JOIN_CHANNEL}"

# --- Music source (pluggable) -------------------------------------------------
# MUSIC_SOURCE selects the primary music source.
#   youtube -> YouTube via yt-dlp (streamed, never downloaded);
#              per-track fallback to JioSaavn if extraction fails.
#              YouTube's bot check blocks the server IP only
#              sometimes — with the account cookies set it often
#              works (proven live 2026-12-01: Sia's "Snowman"
#              played from YouTube on Railway), and its catalog is
#              the full one. A brief Saavn-only detour the same
#              night was rolled back: JioSaavn simply does not
#              carry many songs (no Sia "Snowman", no Kushagra
#              "Finding Her").
#   saavn   -> JioSaavn directly (www.jiosaavn.com), with the
#              saavn.sumit.co instance as its backup.
#   api     -> custom HTTP API at MUSIC_API_BASE (see README contract).
MUSIC_SOURCE = (os.getenv("MUSIC_SOURCE", "youtube") or "youtube").strip().lower()
if MUSIC_SOURCE not in ("youtube", "saavn", "api"):
    MUSIC_SOURCE = "youtube"
MUSIC_API_BASE = os.getenv("MUSIC_API_BASE", "https://saavn.sumit.co")
MUSIC_API_KEY = os.getenv("MUSIC_API_KEY", "")
# Jamendo is the third-level playback fallback (after YouTube and
# Saavn): free developer client id from devportal.jamendo.com.
# Empty = the Jamendo tier stays off and nothing changes.
JAMENDO_CLIENT_ID = (os.getenv("JAMENDO_CLIENT_ID", "") or "").strip()
# YouTube sometimes bot-checks plain yt-dlp requests ("Sign in to confirm
# you're not a bot"). Signed-in browser cookies fix that — set ONE of
# these in .env (keep YouTube logged in in that browser):
#   YT_COOKIES_FROM_BROWSER=firefox   (or chrome / chromium / brave / edge)
#   YT_COOKIES_FILE=/full/path/to/cookies.txt
# On a server (Render / Railway / VPS) there is no browser, so use a
# cookies.txt file there — or, where keeping a file is hard (Render's
# disk is wiped on redeploy), paste the file's base64 in YT_COOKIES_B64
# and the bot writes the file itself at runtime.
YT_COOKIES_FROM_BROWSER = os.getenv("YT_COOKIES_FROM_BROWSER", "").strip().lower()
YT_COOKIES_FILE = os.getenv("YT_COOKIES_FILE", "").strip()
YT_COOKIES_B64 = os.getenv("YT_COOKIES_B64", "").strip()

# --- Image API (pluggable) ---------------------------------------------------
# Empty IMAGE_API_BASE -> free Pollinations fallback (no key needed).
IMAGE_API_BASE = os.getenv("IMAGE_API_BASE", "")
IMAGE_API_KEY = os.getenv("IMAGE_API_KEY", "")
# Image model for OpenRouter (ignored by the other image routes).
IMAGE_MODEL = os.getenv("IMAGE_MODEL", "google/gemini-2.5-flash-image")

# --- Text to speech ---------------------------------------------------------
# When ELEVENLABS_API_KEY is set, /tts uses ElevenLabs (much better
# voice); without a key it falls back to the free gTTS voice. Default
# voice is Sarah — a female voice, picked by the owner (2026-11-24).
ELEVENLABS_API_KEY = os.getenv("ELEVENLABS_API_KEY", "")
ELEVENLABS_VOICE_ID = os.getenv("ELEVENLABS_VOICE_ID", "EXAVITQu4vr4xnSDxMaL")
ELEVENLABS_MODEL = os.getenv("ELEVENLABS_MODEL", "eleven_multilingual_v2")

# --- Egress proxy (VM deployments) -------------------------------------------
# If PROXY_URL (or the standard https_proxy env var) is set, route the
# MTProto clients through it — some hosts cannot reach Telegram DCs
# directly. Format: http://[user:pass@]host:port — value never logged.
def _proxy_dict():
    raw = os.getenv("PROXY_URL", "") or os.getenv("https_proxy", "") \
        or os.getenv("HTTPS_PROXY", "")
    if not raw:
        return None
    try:
        from urllib.parse import urlparse, unquote

        u = urlparse(raw)
        if not u.hostname or not u.port:
            return None
        d = {"scheme": u.scheme or "http", "hostname": u.hostname,
             "port": u.port}
        if u.username:
            d["username"] = unquote(u.username)
        if u.password:
            d["password"] = unquote(u.password)
        return d
    except Exception:
        return None


PROXY = _proxy_dict()

# --- Misc ---------------------------------------------------------------------
SUPPORT_URL = os.getenv("SUPPORT_URL", "https://t.me/Crynchy_chat")
OWNER_URL = os.getenv("OWNER_URL", "https://t.me/rename_osbot")
DEVELOPER_URL = os.getenv("DEVELOPER_URL",
                          "https://www.instagram.com/mr_lulacoder")
BOT_USERNAME = os.getenv("BOT_USERNAME", "")  # filled at runtime if empty
