# Mike X Assistant

A Telegram group **music + assistant bot**, written from scratch by **Lula Coder**.

- Streams music into group voice chats through an assistant (userbot) account
  using the modern pytgcalls / ntgcalls stack.
- Music source is selectable with `MUSIC_SOURCE` (see below). The default is
  **YouTube** via yt-dlp: search and stream-URL extraction only — the direct
  audio URL is handed to the voice-chat layer and **nothing is downloaded**.
  All bot code is our own (the `mike/` package); there is no YukkiMusic code.
- AI image generation (`/img <prompt>`) with a free no-key fallback.
- Full group toolkit: music queue, moderation, auth/blacklist, tag runs,
  welcome screens, join-request tools, fun and utility commands.
- House style: Gearscript small-caps text everywhere, rotating signature
  photos, coloured buttons (primary/success/danger with graceful fallback).

## Requirements

- Linux x86_64 (built and pinned for **Fedora 44**)
- **Python 3.12** (every pin in `requirements.txt` ships cp312 manylinux wheels)
- `ffmpeg` (system package, needed for voice-chat streaming)
- MongoDB (optional — without `MONGO_URI` the bot runs on in-memory storage)
- A Telegram bot token, API_ID/API_HASH, and an assistant string session

## Setup (Fedora)

```bash
bash setup.sh            # dnf installs ffmpeg + python3.12, makes .venv, installs deps
cp .env.example .env     # fill in your values
source .venv/bin/activate
python run.py
```

Manual setup (any Linux with Python 3.12):

```bash
python3.12 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env
python run.py
```

## Configuration (.env)

| Key | Meaning |
|---|---|
| `BOT_TOKEN` | BotFather token for the bot account |
| `API_ID` / `API_HASH` | Telegram app credentials (my.telegram.org) |
| `STRING_SESSION` | Assistant (userbot) session string — joins voice chats and streams |
| `MONGO_URI` | MongoDB connection string (empty = in-memory fallback) |
| `OWNER_ID` | Owner user id (default 8747031526) |
| `SUDO_IDS` | Extra sudo ids, comma separated |
| `LOG_GROUP_ID` | Optional log chat id |
| `FORCE_JOIN_CHANNEL` | Channel users must join first (default `Anime_Shit_main`) |
| `MUSIC_SOURCE` | `youtube` (default), `saavn`, or `api` — primary music source |
| `MUSIC_API_BASE` / `MUSIC_API_KEY` | Your music API for `MUSIC_SOURCE=api` (see contract below) |
| `IMAGE_API_BASE` / `IMAGE_API_KEY` | Your image API (empty = Pollinations fallback) |

Add the bot to a group and **make it an admin** — it needs admin permission
to work. The assistant account must also be in the group for streaming.

## Music sources

`MUSIC_SOURCE` picks the primary source:

- `youtube` (default) — YouTube via yt-dlp's Python API. `/play <name>`
  searches YouTube (`ytsearch`), `/play <youtube link>` plays that video.
  Playback extracts the best audio-only format URL with
  `extract_info(download=False)` and streams it — **no file is downloaded**.
  If YouTube extraction fails for a track (bot-check, region lock, network),
  that track automatically falls back to the JioSaavn adapter and the
  fallback is logged, so `/play` keeps working.
- `saavn` — the built-in JioSaavn unofficial-API adapter
  (`https://saavn.sumit.co`), no key needed.
- `api` — your own HTTP API at `MUSIC_API_BASE`, using this contract:

```
GET {BASE}/search?q=<query>
  -> {"results": [{"id": "...", "title": "...", "artist": "...",
                    "duration": 213, "thumbnail": "https://..."}]}

GET {BASE}/stream?id=<track_id>
  -> {"url": "https://.../song.mp3"}        # direct audio URL
```

If `MUSIC_API_KEY` is set it is sent as `Authorization: Bearer <key>`.

## Image API contract

```
POST {BASE}/generate   {"prompt": "..."}
  -> {"url": "https://.../image.jpg"}   (or a raw image response)
```

With `IMAGE_API_BASE` empty, `/img` uses the free Pollinations service
(`https://image.pollinations.ai/prompt/<prompt>`) — no key needed.

## Commands

Music: `/play /vplay /pause /resume /skip /stop /end /queue /player /shuffle
/loop /seek /seekback /speed /playmode /channelplay`

Admin: `/ban /unban /kick /mute /unmute /promote /demote /del /purge /zombies
/adminlist /owner /report /reload /auth /unauth /blacklist /unblacklist`

Tags: `/rtag /rtag_emoji /gntag /gmtag /utag /admintag /vctag /greet_tag`
plus assistant variants and stop commands (`/rstop /gmstop /stopmention ...`)

Welcome: `/welcome on|off`, `/setwelcome <text>` (placeholders
`{mention} {name} {group}`)

Utility: `/id /info /lang /ping /alive /stats /afk /afkdel /tr /tts /q /st
/stickerid /tiny /sg`

Fun: `/runs /roll /toss /insult /yes /no /shrug /decide /react /shout
/weebify /slap /hug /kiss /dance /couples /ship`

Image: `/img <prompt>` `/imagine <prompt>` `/generate <prompt>`, and reply to
a photo with `/sticker` to convert it.

Sudo: `/sudolist /addsudo /rmsudo /broadcast /eval /logs /logger /restart
/activevc /ac /autoapprove /accept_all /reject_all /requestlog`

## Project layout

```
run.py                  entry point
mike/
  app.py                client assembly + startup
  config.py             .env based configuration
  font.py               Gearscript small-caps helper (fx)
  keyboards.py          coloured buttons with style fallback
  photos.py             rotating signature photos
  db.py                 MongoDB (motor) + in-memory fallback
  music_api.py          music sources: YouTube (yt-dlp) + JioSaavn + custom API
  image_api.py          pluggable image API client + Pollinations fallback
  queue_manager.py      per-chat playback queues
  call.py               voice-chat streaming (pytgcalls on the assistant)
  helpers.py            force-join, permissions, target parsing
  commands.py           command registry
  handlers/             start, welcome, music, admin, tags, utility,
                        fun, image, sudo
assets/photos/          rotating signature photo pool
```

© Lula Coder. All rights reserved.
