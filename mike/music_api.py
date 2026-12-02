# Mike X Assistant — built by Lula Coder
"""Pluggable music source client for Mike X Assistant.

The primary source is selected with the MUSIC_SOURCE env key:

    youtube  YouTube, via yt-dlp's Python API (extract_info, download=False).
             Search uses ytsearch, playback hands the direct audio stream
             URL to the voice-chat layer — files are NEVER downloaded.
    saavn    Built-in JioSaavn adapter (https://saavn.sumit.co).
    api      Custom HTTP API at MUSIC_API_BASE (contract below).

Fallback: when the source is YouTube and extraction fails for a track
(YouTube bot-check, region lock, network error), that track automatically
falls back to the JioSaavn adapter and the fallback is logged, so /play
keeps working.

Expected JSON contract for a custom API (MUSIC_SOURCE=api)
-----------------------------------------------------------
GET {BASE}/search?q=<query>
    -> {"results": [{"id": "...", "title": "...", "artist": "...",
                      "duration": 213, "thumbnail": "https://..."}]}
       (a bare JSON list of the same objects is also accepted)

GET {BASE}/stream?id=<track_id>
    -> {"url": "https://.../song.mp3"}   (direct audio URL)
       ({"stream_url": ...} / {"download_url": ...} also accepted)
"""
import asyncio
import base64
import html
import logging
import os
import re
from dataclasses import dataclass

import httpx

from . import config

log = logging.getLogger("mike.music_api")

SAAVN_BASE = "https://saavn.sumit.co"

_YT_URL_RE = re.compile(
    r"(?:youtube\.com/(?:watch\?v=|shorts/|live/|embed/)|youtu\.be/)"
    r"([A-Za-z0-9_-]{11})")
_YT_ID_RE = re.compile(r"^[A-Za-z0-9_-]{11}$")


def youtube_video_id(text: str) -> str:
    """Return the video id if *text* is a YouTube URL or a bare video id."""
    text = (text or "").strip()
    m = _YT_URL_RE.search(text)
    if m:
        return m.group(1)
    if _YT_ID_RE.match(text) and ("youtube" in text or " " not in text):
        return text
    return ""


_YT_PLAYLIST_RE = re.compile(r"[?&]list=([A-Za-z0-9_-]{10,})")


def youtube_playlist_id(text: str) -> str:
    """Return the playlist id if *text* is a YouTube playlist URL."""
    m = _YT_PLAYLIST_RE.search((text or "").strip())
    return m.group(1) if m else ""


# -- JioSaavn stream URL decryption -------------------------------------------
# JioSaavn responses carry the stream address as "encrypted_media_url":
# a DES-ECB ciphertext (with the key the service's own web player uses)
# of the plain CDN URL. The decryption is small enough to keep in pure
# Python, so no extra package has to be installed for it. Verified
# against a live JioSaavn response on 2026-12-01.

_DES_IP = [58, 50, 42, 34, 26, 18, 10, 2, 60, 52, 44, 36, 28, 20, 12, 4,
           62, 54, 46, 38, 30, 22, 14, 6, 64, 56, 48, 40, 32, 24, 16, 8,
           57, 49, 41, 33, 25, 17, 9, 1, 59, 51, 43, 35, 27, 19, 11, 3,
           61, 53, 45, 37, 29, 21, 13, 5, 63, 55, 47, 39, 31, 23, 15, 7]
_DES_FP = [40, 8, 48, 16, 56, 24, 64, 32, 39, 7, 47, 15, 55, 23, 63, 31,
           38, 6, 46, 14, 54, 22, 62, 30, 37, 5, 45, 13, 53, 21, 61, 29,
           36, 4, 44, 12, 52, 20, 60, 28, 35, 3, 43, 11, 51, 19, 59, 27,
           34, 2, 42, 10, 50, 18, 58, 26, 33, 1, 41, 9, 49, 17, 57, 25]
_DES_E = [32, 1, 2, 3, 4, 5, 4, 5, 6, 7, 8, 9, 8, 9, 10, 11, 12, 13,
          12, 13, 14, 15, 16, 17, 16, 17, 18, 19, 20, 21, 20, 21, 22, 23,
          24, 25, 24, 25, 26, 27, 28, 29, 28, 29, 30, 31, 32, 1]
_DES_P = [16, 7, 20, 21, 29, 12, 28, 17, 1, 15, 23, 26, 5, 18, 31, 10,
          2, 8, 24, 14, 32, 27, 3, 9, 19, 13, 30, 6, 22, 11, 4, 25]
_DES_PC1 = [57, 49, 41, 33, 25, 17, 9, 1, 58, 50, 42, 34, 26, 18, 10, 2,
            59, 51, 43, 35, 27, 19, 11, 3, 60, 52, 44, 36, 63, 55, 47,
            39, 31, 23, 15, 7, 62, 54, 46, 38, 30, 22, 14, 6, 61, 53, 45,
            37, 29, 21, 13, 5, 28, 20, 12, 4]
_DES_PC2 = [14, 17, 11, 24, 1, 5, 3, 28, 15, 6, 21, 10, 23, 19, 12, 4,
            26, 8, 16, 7, 27, 20, 13, 2, 41, 52, 31, 37, 47, 55, 30, 40,
            51, 45, 33, 48, 44, 49, 39, 56, 34, 53, 46, 42, 50, 36, 29, 32]
_DES_ROT = [1, 1, 2, 2, 2, 2, 2, 2, 1, 2, 2, 2, 2, 2, 2, 1]
_DES_S = [
    [14, 4, 13, 1, 2, 15, 11, 8, 3, 10, 6, 12, 5, 9, 0, 7, 0, 15, 7, 4,
     14, 2, 13, 1, 10, 6, 12, 11, 9, 5, 3, 8, 4, 1, 14, 8, 13, 6, 2, 11,
     15, 12, 9, 7, 3, 10, 5, 0, 15, 12, 8, 2, 4, 9, 1, 7, 5, 11, 3, 14,
     10, 0, 6, 13],
    [15, 1, 8, 14, 6, 11, 3, 4, 9, 7, 2, 13, 12, 0, 5, 10, 3, 13, 4, 7,
     15, 2, 8, 14, 12, 0, 1, 10, 6, 9, 11, 5, 0, 14, 7, 11, 10, 4, 13, 1,
     5, 8, 12, 6, 9, 3, 2, 15, 13, 8, 10, 1, 3, 15, 4, 2, 11, 6, 7, 12, 0,
     5, 14, 9],
    [10, 0, 9, 14, 6, 3, 15, 5, 1, 13, 12, 7, 11, 4, 2, 8, 13, 7, 0, 9,
     3, 4, 6, 10, 2, 8, 5, 14, 12, 11, 15, 1, 13, 6, 4, 9, 8, 15, 3, 0,
     11, 1, 2, 12, 5, 10, 14, 7, 1, 10, 13, 0, 6, 9, 8, 7, 4, 15, 14, 3,
     11, 5, 2, 12],
    [7, 13, 14, 3, 0, 6, 9, 10, 1, 2, 8, 5, 11, 12, 4, 15, 13, 8, 11, 5,
     6, 15, 0, 3, 4, 7, 2, 12, 1, 10, 14, 9, 10, 6, 9, 0, 12, 11, 7, 13,
     15, 1, 3, 14, 5, 2, 8, 4, 3, 15, 0, 6, 10, 1, 13, 8, 9, 4, 5, 11, 12,
     7, 2, 14],
    [2, 12, 4, 1, 7, 10, 11, 6, 8, 5, 3, 15, 13, 0, 14, 9, 14, 11, 2, 12,
     4, 7, 13, 1, 5, 0, 15, 10, 3, 9, 8, 6, 4, 2, 1, 11, 10, 13, 7, 8, 15,
     9, 12, 5, 6, 3, 0, 14, 11, 8, 12, 7, 1, 14, 2, 13, 6, 15, 0, 9, 10, 4,
     5, 3],
    [12, 1, 10, 15, 9, 2, 6, 8, 0, 13, 3, 4, 14, 7, 5, 11, 10, 15, 4, 2,
     7, 12, 9, 5, 6, 1, 13, 14, 0, 11, 3, 8, 9, 14, 15, 5, 2, 8, 12, 3, 7,
     0, 4, 10, 1, 13, 11, 6, 4, 3, 2, 12, 9, 5, 15, 10, 11, 14, 1, 7, 6, 0,
     8, 13],
    [4, 11, 2, 14, 15, 0, 8, 13, 3, 12, 9, 7, 5, 10, 6, 1, 13, 0, 11, 7,
     4, 9, 1, 10, 14, 3, 5, 12, 2, 15, 8, 6, 1, 4, 11, 13, 12, 3, 7, 14,
     10, 15, 6, 8, 0, 5, 9, 2, 6, 11, 13, 8, 1, 4, 10, 7, 9, 5, 0, 15, 14,
     2, 3, 12],
    [13, 2, 8, 4, 6, 15, 11, 1, 10, 9, 3, 14, 5, 0, 12, 7, 1, 15, 13, 8,
     10, 3, 7, 4, 12, 5, 6, 11, 0, 14, 9, 2, 7, 11, 4, 1, 9, 12, 14, 2, 0,
     6, 10, 13, 15, 3, 5, 8, 2, 1, 14, 7, 4, 10, 8, 13, 15, 12, 9, 0, 3, 5,
     6, 11]]


def _des_perm(bits, table):
    return [bits[t - 1] for t in table]


def _des_subkeys(key: bytes):
    bits = [(b >> (7 - i)) & 1 for b in key for i in range(8)]
    cd = _des_perm(bits, _DES_PC1)
    c, d = cd[:28], cd[28:]
    keys = []
    for r in _DES_ROT:
        c = c[r:] + c[:r]
        d = d[r:] + d[:r]
        keys.append(_des_perm(c + d, _DES_PC2))
    return keys


def _des_f(r, k):
    x = [a ^ b for a, b in zip(_des_perm(r, _DES_E), k)]
    out = []
    for i in range(8):
        chunk = x[i * 6:(i + 1) * 6]
        row = (chunk[0] << 1) | chunk[5]
        col = ((chunk[1] << 3) | (chunk[2] << 2)
               | (chunk[3] << 1) | chunk[4])
        v = _DES_S[i][row * 16 + col]
        out += [(v >> (3 - j)) & 1 for j in range(4)]
    return _des_perm(out, _DES_P)


def _decrypt_media_url(enc_b64: str) -> str:
    """Decrypt a JioSaavn encrypted_media_url into the plain CDN
    stream URL (base quality, _96.mp4 — callers may upgrade the
    bitrate marker when the song offers 320kbps)."""
    raw = base64.b64decode(enc_b64)
    keys = _des_subkeys(b"38346591")
    out = bytearray()
    for off in range(0, len(raw), 8):
        bits = [(b >> (7 - i)) & 1
                for b in raw[off:off + 8] for i in range(8)]
        bits = _des_perm(bits, _DES_IP)
        l, r = bits[:32], bits[32:]
        for k in reversed(keys):
            l, r = r, [a ^ b for a, b in zip(l, _des_f(r, k))]
        bits = _des_perm(r + l, _DES_FP)
        out += bytes(sum(bits[i + j] << (7 - j) for j in range(8))
                     for i in range(0, 64, 8))
    if out:
        pad = out[-1]
        if 1 <= pad <= 8:
            del out[-pad:]
    return bytes(out).decode("utf-8", "replace").strip()


_COVER_MARKERS = ("karaoke", "piano version", "originally performed",
                  "originally perfomed", "instrumental", "tribute",
                  "in the style of", "backing track", "lullaby",
                  "cover version", "(cover")


def _is_cover_version(title: str) -> bool:
    """True for karaoke / piano / cover renditions — the versions
    JioSaavn search ranks above the real song."""
    t = (title or "").lower()
    return any(m in t for m in _COVER_MARKERS)


_JIO_UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
           "AppleWebKit/537.36 (KHTML, like Gecko) "
           "Chrome/120.0 Safari/537.36")


@dataclass
class Track:
    id: str
    title: str
    artist: str = ""
    duration: int = 0  # seconds
    thumbnail: str = ""
    stream_url: str = ""  # filled lazily by get_stream_url
    requested_by: int = 0
    video: bool = False
    source: str = ""  # youtube | saavn | api — which adapter produced it

    @property
    def duration_str(self) -> str:
        if not self.duration:
            return "--:--"
        return f"{self.duration // 60}:{self.duration % 60:02d}"


class MusicAPI:
    def __init__(self, base: str | None = None, key: str | None = None,
                 source: str | None = None):
        self.base = (base if base is not None else config.MUSIC_API_BASE).rstrip("/")
        self.key = key if key is not None else config.MUSIC_API_KEY
        self.source = source if source is not None else config.MUSIC_SOURCE
        # A saavn base with MUSIC_SOURCE=api still means the Saavn adapter.
        if self.source == "api" and "saavn" in self.base:
            self.source = "saavn"
        self.saavn_base = self.base if "saavn" in self.base else SAAVN_BASE

    def _headers(self) -> dict:
        return {"Authorization": f"Bearer {self.key}"} if self.key else {}

    @staticmethod
    def _http(timeout: int = 20, verify: bool = True) -> httpx.AsyncClient:
        # trust_env=False: this VM's NO_PROXY contains "[::1]", which
        # crashes httpx's env-pattern parsing. Pass the egress proxy
        # explicitly instead (unset on a normal PC -> direct connection).
        proxy = (os.getenv("https_proxy") or os.getenv("HTTPS_PROXY")
                 or os.getenv("http_proxy") or os.getenv("HTTP_PROXY") or "")
        kw = {"timeout": timeout, "trust_env": False, "verify": verify}
        if proxy:
            kw["proxy"] = proxy
        return httpx.AsyncClient(**kw)

    # -- public interface -----------------------------------------------------
    async def search(self, query: str, limit: int = 5) -> list[Track]:
        query = (query or "").strip()
        if self.source == "youtube":
            if youtube_playlist_id(query) and not youtube_video_id(query):
                return await self.playlist(query)
            vid = youtube_video_id(query)
            if vid:
                track = await self._youtube_track(vid)
                return [track] if track else []
            # One retry before giving up on YouTube: through the
            # WARP tunnel a transfer occasionally dies mid-read
            # (SSL UNEXPECTED_EOF, seen live on Railway) and a
            # second attempt usually gets the page whole.
            last: Exception | None = None
            for _ in range(2):
                try:
                    return await self._youtube_search(query, limit)
                except Exception as e:
                    last = e
            log.warning("YouTube search failed for %r (%s) — "
                        "falling back to Saavn", query, last)
            return await self._saavn_search(query, limit)
        if self.source == "saavn":
            return await self._saavn_search(query, limit)
        return await self._generic_search(query, limit)

    async def get_stream_url(self, track: Track) -> str:
        if track.stream_url:
            return track.stream_url
        src = track.source or self.source
        if src == "youtube":
            try:
                url = await self._youtube_stream(track)
            except Exception as e:
                log.warning("YouTube stream failed for %r (%s) — "
                            "falling back to Saavn", track.title, e)
                url = await self._saavn_fallback_stream(track)
        elif src == "saavn":
            url = await self._saavn_stream(track.id)
        else:
            url = await self._generic_stream(track.id)
        track.stream_url = url
        return url

    @staticmethod
    def _clean_query(title: str) -> str:
        """Reduce a YouTube-style title to a Saavn search phrase.

        Keeps BOTH halves of "Artist - Title". An earlier version
        cut everything after the dash, which reduced
        "Sia - Snowman" to just "Sia" — and the fallback then
        played whatever the first hit for "Sia" happened to be.
        Brackets and filler words (official, video, lyrics...)
        still go."""
        q = (title or "").split("|")[0]
        q = re.sub(r"[\(\[][^\)\]]*[\)\]]", " ", q)
        q = q.replace("-", " ").replace(":", " ")
        q = re.sub(r"(?i)\b(full|official|lyrical|lyrics|video|audio|song|"
                   r"hd|4k|mv)\b", " ", q)
        return re.sub(r"\s+", " ", q).strip(" -") or (title or "")

    @staticmethod
    def _tokens(text: str) -> set:
        return set(re.findall(r"[a-z0-9]+", (text or "").lower()))

    @classmethod
    def _match_score(cls, track: Track, cand: Track) -> float:
        """How likely a Saavn candidate is the same song as the
        YouTube track: shared title/artist words dominate, and a
        close duration is strong extra evidence."""
        want = cls._tokens(cls._clean_query(track.title))
        if not want:
            return 0.0
        got = cls._tokens(cand.title) | cls._tokens(cand.artist)
        score = (len(want & got) / len(want)) * 2.0
        if cls._tokens(track.artist) & cls._tokens(cand.artist):
            score += 0.35
        if track.duration and cand.duration:
            diff = abs(track.duration - cand.duration)
            if diff <= 5:
                score += 0.75
            elif diff <= 15:
                score += 0.35
            elif diff > 45:
                score -= 0.75
        return score

    async def _saavn_fallback_stream(self, track: Track) -> str:
        """Find the same song on Saavn and stream that — by
        matching, never by grabbing the first search hit. If Saavn
        has no good match, Jamendo gets one chance as the third
        level (same matching standard). A wrong song is worse
        than none: when nothing matches well enough this raises,
        and /play reports the song was not found."""
        clean = self._clean_query(track.title)
        queries = [clean]
        if track.artist:
            queries.append(
                f"{clean} {track.artist.split(',')[0]}".strip())
        best, best_score = None, 0.0
        for q in queries:
            if not q:
                continue
            for cand in await self._saavn_search(q, 5):
                if _is_cover_version(cand.title):
                    continue  # a cover / karaoke rendition is not
                    # the song — never a valid stand-in for the
                    # original track. Token overlap let a karaoke
                    # version win once (score 2.35, Railway log
                    # 2026-12-01) and play as music-only audio
                    # under the original's now-playing card.
                s = self._match_score(track, cand)
                if s > best_score:
                    best, best_score = cand, s
            if best_score >= 2.6:
                break  # near-certain match — stop searching
        if best is None or best_score < 1.2:
            url = await self._jamendo_fallback(track, clean)
            if url:
                return url
            raise ValueError(
                f"no Saavn fallback found for {track.title!r}")
        log.info("Saavn fallback matched %r -> %r by %s (score %.2f)",
                 track.title, best.title, best.artist, best_score)
        return await self._saavn_stream(best.id)

    # -- Jamendo (third-level fallback) ---------------------------------------
    # Independent / Creative Commons catalogue — it will not have
    # mainstream hits, but as a last resort before giving up it
    # occasionally saves a play, held to the same matching standard
    # as Saavn (a wrong song is still worse than none). Needs a
    # free JAMENDO_CLIENT_ID (devportal.jamendo.com); without one
    # this tier is skipped silently.

    async def _jamendo_search(self, query: str,
                              limit: int) -> list[Track]:
        cid = config.JAMENDO_CLIENT_ID
        if not cid:
            return []
        async with self._http() as http:
            r = await http.get(
                "https://api.jamendo.com/v3.0/tracks/",
                params={"client_id": cid, "format": "json",
                        "limit": limit, "search": query,
                        "audioformat": "mp32"})
            r.raise_for_status()
            data = r.json()
        out = []
        for it in (data.get("results") or []):
            audio = str(it.get("audio") or "")
            if not audio:
                continue
            out.append(Track(
                id=str(it.get("id") or ""),
                title=html.unescape(str(it.get("name") or "Unknown")),
                artist=str(it.get("artist_name") or ""),
                duration=int(float(it.get("duration") or 0)),
                thumbnail=str(it.get("image") or ""),
                stream_url=audio,
                source="jamendo"))
        return out

    async def _jamendo_fallback(self, track: Track, clean: str) -> str:
        """Last resort: the same song on Jamendo, matched with the
        same scoring as the Saavn fallback. Returns "" when the
        tier is off, unreachable, or has no good match."""
        if not config.JAMENDO_CLIENT_ID:
            return ""
        try:
            results = await self._jamendo_search(clean, 10)
        except Exception as e:
            log.warning("Jamendo fallback failed (%s)", e)
            return ""
        best, best_score = None, 0.0
        for cand in results:
            if _is_cover_version(cand.title):
                continue  # same rule as the Saavn fallback
            s = self._match_score(track, cand)
            if s > best_score:
                best, best_score = cand, s
        if best is None or best_score < 1.2:
            return ""
        log.info("Jamendo fallback matched %r -> %r by %s (score %.2f)",
                 track.title, best.title, best.artist, best_score)
        return best.stream_url

    # -- YouTube adapter (yt-dlp, streaming only — never downloads) ------------
    def _ydl_opts(self, fmt: str | None = None, flat: bool = False) -> dict:
        opts = {
            "quiet": True,
            "no_warnings": True,
            "noplaylist": True,
            "skip_download": True,
            "socket_timeout": 20,
            "retries": 2,
            "extractor_retries": 3,
            # The VM egress proxy MITMs TLS with its own CA; yt-dlp's
            # bundled CA store rejects it. Public URL extraction only.
            "nocheckcertificate": True,
        }
        if fmt:
            opts["format"] = fmt
        if flat:
            opts["extract_flat"] = True
        proxy = (os.getenv("https_proxy") or os.getenv("HTTPS_PROXY")
                 or os.getenv("PROXY_URL") or "")
        if proxy:
            opts["proxy"] = proxy
        # YouTube bot-check ("Sign in to confirm you're not a bot") is
        # fixed by signed-in cookies — see config.YT_COOKIES_*.
        cookies_file = (getattr(config, "YT_COOKIES_FILE", "") or "").strip()
        cookies_b64 = (getattr(config, "YT_COOKIES_B64", "") or "").strip()
        cookies_browser = (getattr(config, "YT_COOKIES_FROM_BROWSER", "")
                           or "").strip()
        if cookies_file:
            opts["cookiefile"] = cookies_file
        elif cookies_b64:
            # Server deploys without a browser or a stable disk (Render):
            # the cookies.txt content arrives base64-encoded in the env
            # and the bot writes the file itself.
            try:
                import base64
                import tempfile

                path = os.path.join(tempfile.gettempdir(),
                                    "mike_yt_cookies.txt")
                with open(path, "wb") as fh:
                    fh.write(base64.b64decode(cookies_b64))
                opts["cookiefile"] = path
            except Exception:
                pass
        elif cookies_browser:
            opts["cookiesfrombrowser"] = (cookies_browser,)
        return opts

    def _yt_extract(self, target: str, fmt: str | None = None,
                    flat: bool = False) -> dict:
        import yt_dlp

        with yt_dlp.YoutubeDL(self._ydl_opts(fmt, flat)) as ydl:
            return ydl.extract_info(target, download=False)

    @staticmethod
    def _track_from_yt(info: dict) -> Track:
        thumbs = info.get("thumbnails") or []
        thumb = thumbs[-1].get("url", "") if thumbs else info.get("thumbnail", "")
        return Track(
            id=str(info.get("id", "")),
            title=str(info.get("title", "Unknown")),
            artist=str(info.get("uploader") or info.get("channel") or ""),
            duration=int(info.get("duration", 0) or 0),
            thumbnail=str(thumb or ""),
            source="youtube",
        )

    async def _youtube_search(self, query: str, limit: int) -> list[Track]:
        info = await asyncio.to_thread(
            self._yt_extract, f"ytsearch{limit}:{query}", None, True)
        out = []
        for entry in info.get("entries") or []:
            if entry:
                out.append(self._track_from_yt(entry))
        return out

    async def _youtube_track(self, video_id: str) -> Track | None:
        try:
            info = await asyncio.to_thread(
                self._yt_extract, f"https://www.youtube.com/watch?v={video_id}")
        except Exception as e:
            log.warning("YouTube lookup failed for %s: %s", video_id, e)
            return None
        return self._track_from_yt(info) if info else None

    def _yt_extract_playlist(self, url: str, limit: int) -> dict:
        import yt_dlp

        opts = self._ydl_opts(flat=True)
        opts["noplaylist"] = False
        opts["playlistend"] = limit
        with yt_dlp.YoutubeDL(opts) as ydl:
            return ydl.extract_info(url, download=False)

    async def playlist(self, query: str, limit: int = 25) -> list[Track]:
        """Tracks of a YouTube playlist URL — empty list when *query* is
        not a playlist link. Streams stay lazy: each queued track's URL
        is resolved only when its turn to play comes."""
        if self.source != "youtube":
            return []
        pid = youtube_playlist_id(query)
        if not pid:
            return []
        url = f"https://www.youtube.com/playlist?list={pid}"
        info = await asyncio.to_thread(self._yt_extract_playlist, url, limit)
        out = []
        for entry in (info or {}).get("entries") or []:
            if not entry:
                continue
            track = self._track_from_yt(entry)
            if track.id and not track.thumbnail:
                track.thumbnail = (
                    f"https://i.ytimg.com/vi/{track.id}/hqdefault.jpg")
            if track.id:
                out.append(track)
        return out

    async def _youtube_stream(self, track: Track) -> str:
        fmt = "best[ext=mp4]/best" if track.video else "bestaudio/best"
        watch = f"https://www.youtube.com/watch?v={track.id}"
        try:
            info = await asyncio.to_thread(self._yt_extract, watch, fmt)
        except Exception as e:
            if "format" not in str(e).lower():
                raise
            # Some videos offer none of the preferred formats ("Requested
            # format is not available") — retry with no format filter
            # and let the manual picker below choose from what exists.
            info = await asyncio.to_thread(self._yt_extract, watch, None)
        if not info:
            raise ValueError("YouTube returned no info")
        if info.get("url"):
            return str(info["url"])
        formats = info.get("formats") or []
        if track.video:
            for f in reversed(formats):
                if f.get("url") and f.get("vcodec") not in (None, "none"):
                    return str(f["url"])
        else:
            audio = [f for f in formats
                     if f.get("url") and f.get("acodec") not in (None, "none")
                     and f.get("vcodec") in (None, "none")]
            if audio:
                audio.sort(key=lambda f: f.get("abr") or 0)
                return str(audio[-1]["url"])
            for f in reversed(formats):
                if f.get("url") and f.get("acodec") not in (None, "none"):
                    return str(f["url"])
        raise ValueError("YouTube returned no playable format")

    # -- generic custom API ---------------------------------------------------
    async def _generic_search(self, query: str, limit: int) -> list[Track]:
        async with self._http() as http:
            r = await http.get(f"{self.base}/search",
                               params={"q": query}, headers=self._headers())
            r.raise_for_status()
            data = r.json()
        items = data.get("results", data) if isinstance(data, dict) else data
        out = []
        for it in (items or [])[:limit]:
            out.append(Track(
                id=str(it.get("id", "")),
                title=str(it.get("title", "Unknown")),
                artist=str(it.get("artist", it.get("artists", ""))),
                duration=int(it.get("duration", 0) or 0),
                thumbnail=str(it.get("thumbnail", it.get("image", ""))),
                source="api",
            ))
        return out

    async def _generic_stream(self, track_id: str) -> str:
        async with self._http() as http:
            r = await http.get(f"{self.base}/stream",
                               params={"id": track_id}, headers=self._headers())
            r.raise_for_status()
            data = r.json()
        if isinstance(data, str):
            return data
        for key in ("url", "stream_url", "download_url", "link"):
            if data.get(key):
                return str(data[key])
        raise ValueError("music API stream response had no url field")

    # -- JioSaavn adapter (https://saavn.sumit.co) ------------------------------
    async def _saavn_get(self, path: str,
                         params: dict | None = None) -> dict:
        """GET JSON from the Saavn API, riding out its rate limits.

        saavn.sumit.co is a free shared instance: from a busy IP it
        answers 429 Too Many Requests for a while (seen live on
        Railway, 2026-12-01 — a single 429 killed a /play outright).
        A couple of short waits clear most of those windows, so
        retry before giving up; if it is still limited, fail with a
        human line instead of the raw HTTP error text."""
        # verify=False ONLY here: saavn.sumit.co serves a certificate
        # that is not valid for its own hostname, so verified requests
        # always fail with CERTIFICATE_VERIFY_FAILED. Only public song
        # data is fetched from it — no key or login is ever sent there.
        for wait in (0, 3, 7):
            if wait:
                await asyncio.sleep(wait)
            try:
                async with self._http(verify=False) as http:
                    r = await http.get(f"{self.saavn_base}{path}",
                                       params=params)
                    r.raise_for_status()
                    return r.json()
            except httpx.HTTPStatusError as e:
                if e.response.status_code != 429:
                    raise
                log.warning("Saavn API rate-limited (429) on %s", path)
        raise ValueError("the music server is busy right now "
                         "(rate limit) — try again in a minute")

    async def _sumit_search(self, query: str, limit: int) -> list[Track]:
        data = await self._saavn_get(
            "/api/search/songs", {"query": query, "limit": limit})
        results = ((data.get("data") or {}).get("results")) or []
        out = []
        for it in results[:limit]:
            artists = it.get("artists") or {}
            names = [a.get("name", "") for a in (artists.get("primary") or [])]
            image = it.get("image") or []
            thumb = image[-1].get("url", "") if image else ""
            out.append(Track(
                id=str(it.get("id", "")),
                title=str(it.get("name", "Unknown")),
                artist=", ".join(n for n in names if n),
                duration=int(it.get("duration", 0) or 0),
                thumbnail=thumb,
                source="saavn",
            ))
        return out

    async def _sumit_stream(self, track_id: str) -> str:
        data = await self._saavn_get(f"/api/songs/{track_id}")
        songs = data.get("data") or []
        if not songs:
            raise ValueError("song not found on music API")
        downloads = songs[0].get("downloadUrl") or []
        if not downloads:
            raise ValueError("no stream url returned by music API")
        return str(downloads[-1].get("url", ""))  # highest quality last

    # -- direct JioSaavn (www.jiosaavn.com) -----------------------------------
    # The service's own production API: the same catalogue the
    # sumit.co instance proxies, without the middleman whose shared
    # traffic caused the 429 rate limits. Search results already
    # carry everything needed (including the encrypted stream URL),
    # so a search costs one call and playback none at all.

    async def _jio_get(self, call: str, **params) -> dict:
        q = {"__call": call, "_format": "json", "_marker": "0",
             "ctx": "web6dot0", "api_version": "4"}
        q.update(params)
        last = None
        for attempt in (1, 2):
            try:
                async with self._http() as http:
                    r = await http.get(
                        "https://www.jiosaavn.com/api.php", params=q,
                        headers={"User-Agent": _JIO_UA})
                    r.raise_for_status()
                    return r.json()
            except Exception as e:
                last = e
                if attempt == 1:
                    await asyncio.sleep(2)
        raise last

    def _jio_track(self, item: dict) -> Track | None:
        more = item.get("more_info") or {}
        tid = str(item.get("id") or "")
        if not tid:
            return None
        amap = item.get("artistMap") or more.get("artistMap") or {}
        names = [a.get("name", "") for a in
                 (amap.get("primary_artists") or [])]
        if not names:
            names = [s.strip() for s in
                     (more.get("singers") or "").split(",") if s.strip()]
        stream = ""
        enc = (more.get("encrypted_media_url")
               or item.get("encrypted_media_url"))
        if enc:
            try:
                url = _decrypt_media_url(str(enc))
                if (url.endswith("_96.mp4")
                        and str(more.get("320kbps")) == "true"):
                    url = url[:-7] + "_320.mp4"
                if url.startswith("http"):
                    stream = url
            except Exception:
                stream = ""
        return Track(
            id=tid,
            title=html.unescape(str(item.get("title") or "Unknown")),
            artist=", ".join(n for n in names if n),
            duration=int(more.get("duration")
                         or item.get("duration") or 0),
            thumbnail=str(item.get("image") or "").replace(
                "150x150", "500x500"),
            stream_url=stream,
            source="saavn")

    async def _jio_search(self, query: str, limit: int) -> list[Track]:
        data = await self._jio_get("search.getResults", q=query,
                                   n=max(limit, 12), p=1)
        out = []
        for item in (data.get("results") or []):
            try:
                t = self._jio_track(item)
            except Exception:
                continue
            if t is not None:
                out.append(t)
        return out

    async def _jio_stream(self, track_id: str) -> str:
        data = await self._jio_get("song.getDetails", pids=track_id)
        item = None
        if isinstance(data, dict):
            item = data.get(track_id)
            if item is None and data.get("songs"):
                item = data["songs"][0]
        if not item:
            raise ValueError("song not found on JioSaavn")
        t = self._jio_track(item)
        if t is None or not t.stream_url:
            raise ValueError("no stream url from JioSaavn")
        return t.stream_url

    async def _saavn_search(self, query: str, limit: int) -> list[Track]:
        """Direct JioSaavn first; the sumit.co instance is the
        backup when the direct API fails or finds nothing.

        Results are re-ordered so plain versions come before
        cover / karaoke / piano renditions: JioSaavn search loves
        burying the real song under those, and /play takes the
        first hit. Order inside each group is kept as returned."""
        try:
            out = await self._jio_search(query, limit)
            if not out:
                out = await self._sumit_search(query, limit)
        except Exception as e:
            log.warning("direct JioSaavn search failed (%s) — "
                        "using the sumit instance", e)
            out = await self._sumit_search(query, limit)
        clean = [t for t in out if not _is_cover_version(t.title)]
        covers = [t for t in out if _is_cover_version(t.title)]
        return clean + covers

    async def _saavn_stream(self, track_id: str) -> str:
        """Direct JioSaavn first; the sumit.co instance backs it up."""
        try:
            return await self._jio_stream(track_id)
        except Exception as e:
            log.warning("direct JioSaavn stream failed (%s) — "
                        "using the sumit instance", e)
            return await self._sumit_stream(track_id)


music_api = MusicAPI()
