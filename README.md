<h2 align="center">
    ────「 ᴍɪᴋᴇ x ᴀꜱꜱɪꜱᴛᴀɴᴛ 」────
</h2>

<p align="center">
  <img src="https://i.ibb.co/svqrnF5g/9dc0f67f-c849-45ba-b662-9bf97adec5ef.jpg" width="100%" alt="Mike X Assistant">
</p>

<p align="center"><b>ᴛᴇʟᴇɢʀᴀᴍ ᴍᴜꜱɪᴄ ʙᴏᴛ ꜰᴏʀ ɢʀᴏᴜᴘꜱ · ᴠᴏɪᴄᴇ-ᴄʜᴀᴛ ᴘʟᴀʏʙᴀᴄᴋ · ᴀᴅᴍɪɴ ᴛᴏᴏʟꜱ · ꜰᴜɴ · ᴘɪᴄᴛᴜʀᴇꜱ</b></p>

<p align="center">
  <img src="https://img.shields.io/badge/Python-3.12-3776AB?style=flat-square&logo=python&logoColor=white" alt="Python 3.12">
  <img src="https://img.shields.io/badge/Kurigram-Pyrogram%20fork-2CA5E0?style=flat-square&logo=telegram&logoColor=white" alt="Kurigram">
  <img src="https://img.shields.io/badge/MongoDB-Motor-47A248?style=flat-square&logo=mongodb&logoColor=white" alt="MongoDB">
  <img src="https://img.shields.io/badge/Docker-ready-2496ED?style=flat-square&logo=docker&logoColor=white" alt="Docker">
  <img src="https://img.shields.io/badge/Commands-125-38BDF8?style=flat-square" alt="125 commands">
</p>

> One bot for voice-chat music, group admin tools, filters, fun and pictures.
> No coding knowledge needed. Follow the steps, one by one.

---

<h3 align="center">「 ꜰᴇᴀᴛᴜʀᴇꜱ 」</h3>

- **ᴍᴜꜱɪᴄ:** songs play in the voice chat from YouTube, with JioSaavn as fallback. Karaoke and cover versions are refused, so the song you asked for is the song that plays.
- **ǫᴜᴇᴜᴇ:** playlists, a queue, and a picker list when two different songs share one name.
- **ᴀꜱꜱɪꜱᴛᴀɴᴛ ᴀᴄᴄᴏᴜɴᴛ:** joins a group by itself through an invite link when a song is played.
- **ɢʀᴏᴜᴘ ᴛᴏᴏʟꜱ:** admin tools, filters, welcome messages, a tag-all family and the attack game.
- **ᴍᴇᴅɪᴀ:** `/img` makes pictures and `/tts` speaks your text as a voice message.
- **ꜱᴇꜱꜱɪᴏɴ:** set from the bot's own DM with `/setstring` and stored in the database.
- **ᴀʟᴇʀᴛꜱ:** bot errors and YouTube-cookie expiry alerts go straight to the owner's DM.

<p align="center">
  <img src="https://storage0.gifvibe.com/lpJFPnqOmtgB3GsBCs.gif" width="60%" alt="Music time">
</p>

---

<h3 align="center">「 ᴛᴇᴄʜɴᴏʟᴏɢʏ 」</h3>

| Part | Technology |
|---|---|
| Language | Python 3.12 |
| Bot and assistant | Kurigram (Pyrogram fork) |
| Voice chat | PyTgCalls + NTgCalls |
| Database | MongoDB (Motor) |
| YouTube | yt-dlp + yt-dlp-ejs, with the Deno runtime |
| Fallback music | JioSaavn API, Jamendo API |
| Voice messages | ElevenLabs |
| Media work | FFmpeg |
| Packaging | Docker |

---

<h3 align="center">「 ᴄᴏᴍᴍᴀɴᴅꜱ 」</h3>

<p align="center"><b>125 commands in total</b></p>

<details>
<summary><b>ᴏᴘᴇɴ ᴛʜᴇ ꜰᴜʟʟ ʟɪꜱᴛ</b></summary>
<br>

| Category | Commands |
|---|---|
| **Basics** | `/start`, `/help`, `/all_cmds`, `/bug` |
| **Music** | `/play`, `/vplay`, `/pause`, `/resume`, `/skip`, `/stop`, `/end`, `/queue`, `/player`, `/shuffle`, `/loop`, `/seek`, `/seekback`, `/speed`, `/playmode`, `/channelplay`, `/activevc` |
| **Admin** | `/ban`, `/unban`, `/kick`, `/mute`, `/unmute`, `/promote`, `/demote`, `/del`, `/purge`, `/zombies`, `/adminlist`, `/owner`, `/report`, `/welcome`, `/setwelcome` |
| **Filters** | `/filter`, `/filters`, `/delfilter`, `/clearfilters`, `/stopall` |
| **Tag family** | `/rtag`, `/rtag_emoji`, `/rstop`, `/gntag`, `/gmtag`, `/gmstop`, `/utag`, `/stopmention`, `/admintag`, `/vctag`, `/greet_tag`, `/greet_tag_stop`, and the matching `*_assistant` versions |
| **Fun** | `/attack`, `/stopattack`, `/slap`, `/punch`, `/hug`, `/kiss`, `/dance`, `/couples`, `/ship`, `/roll`, `/toss`, `/decide`, `/insult`, `/shout`, `/weebify`, `/tiny`, `/shrug`, `/react`, `/runs`, `/yes`, `/no` |
| **Useful** | `/id`, `/info`, `/lang`, `/ping`, `/alive`, `/tr`, `/tts`, `/img`, `/imagine`, `/generate`, `/afk`, `/afkdel`, `/q`, `/st`, `/stickerid`, `/sg` |
| **Owner** | `/auth`, `/unauth`, `/blacklist`, `/unblacklist`, `/reload`, `/autoapprove`, `/accept_all`, `/reject_all`, `/protect`, `/unprotect`, `/delstring`, `/setstring`, `/stringstatus`, `/stats`, `/stats_group`, `/stats_user`, `/sudolist`, `/ac`, `/broadcast`, `/eval`, `/logs`, `/logger`, `/restart`, `/addsudo`, `/rmsudo`, `/requestlog` |

</details>

---

<h3 align="center">「 ꜱᴇᴛᴜᴘ 」</h3>

**Requirements:** a bot token from @BotFather, the API ID and hash from my.telegram.org, one extra Telegram account to act as the assistant, and Python 3.12 with FFmpeg.

```bash
git clone https://github.com/lula-coder02/mike-x-assistant.git
cd mike-x-assistant
pip install -r requirements.txt
cp .env.example .env   # fill in your values first
python run.py
```

1. On Fedora, `bash setup.sh` installs everything for you.
2. Fill in `.env` before starting (see the config table below).
3. Open the bot's DM, send `/setstring` and follow the steps: number, code, password. The session saves in the database and the bot restarts itself.
4. Add the bot to your group as admin, start a voice chat and `/play` a song.

---

<h3 align="center">「 ᴅᴇᴘʟᴏʏᴍᴇɴᴛ 」</h3>

The same code runs on all platforms below. Pick one, and run the bot in **only one place at a time**: two copies together kill the assistant session.

<details>
<summary><b>ʀᴀɪʟᴡᴀʏ</b></summary>
<br>

1. Push the code to GitHub. Open [railway.app](https://railway.app), create a new project and deploy from your GitHub repo.
2. Open the service's variables and add every value from the config table below.
3. In settings, set the start command to `bash start.sh`. The Dockerfile builds everything else itself.
4. Deploy. When the log shows the bot's name, it is live.

</details>

<details>
<summary><b>ʀᴇɴᴅᴇʀ</b></summary>
<br>

1. Push the code to GitHub. Open [render.com](https://render.com), create a new web service and pick this repo. The `render.yaml` file is read on its own.
2. Add every value from the config table as environment variables.
3. Create the service. It builds and starts by itself.
4. Free services sleep when idle; a paid instance stays awake all day.

</details>

<details>
<summary><b>ʜᴇʀᴏᴋᴜ</b></summary>
<br>

```bash
heroku create
heroku buildpacks:add heroku/python
heroku buildpacks:add https://github.com/jonathanong/heroku-buildpack-ffmpeg-latest
heroku config:set BOT_TOKEN=...   # repeat for the rest of the config table
git push heroku main
```

The `Procfile` starts the bot.

</details>

<details>
<summary><b>ᴠᴘꜱ</b></summary>
<br>

1. Install Python 3.12, FFmpeg and Deno on the server, and keep a MongoDB link ready (Atlas works).
2. Clone this repo, make a venv and run `pip install -r requirements.txt`.
3. Fill in `.env` from the config table.
4. For auto-start, copy `mike.service` to `/etc/systemd/system/`, fix the paths inside it, then run `systemctl enable --now mike`.
5. The Docker way also works: `docker compose up -d --build`

</details>

<details>
<summary><b>ʏᴏᴜʀ ᴏᴡɴ ᴄᴏᴍᴘᴜᴛᴇʀ</b></summary>
<br>

Follow the setup steps above and leave `python run.py` running. The bot stays online only while the computer is on.

</details>

---

<h3 align="center">「 ᴄᴏɴꜰɪɢᴜʀᴀᴛɪᴏɴ 」</h3>

<details>
<summary><b>ᴏᴘᴇɴ ᴛʜᴇ ꜰᴜʟʟ ʟɪꜱᴛ</b></summary>
<br>

| Value | Meaning |
|---|---|
| `BOT_TOKEN` | The token @BotFather gave you |
| `API_ID` / `API_HASH` | The two values from my.telegram.org |
| `OWNER_ID` | Your own Telegram ID number |
| `SUDO_IDS` | IDs of people who can use owner commands, separated by commas |
| `MONGO_URI` | Database address. The assistant session and all settings live here. Keep it filled, or the bot forgets everything on restart |
| `MONGO_DB` | Database name. The default is fine |
| `STRING_SESSION` | Only for the manual way (`python session_genrate.py`). The `/setstring` way stores it in the database, and that one wins |
| `MUSIC_SOURCE` | Where songs come from: `youtube` (default) or `saavn` |
| `YT_COOKIES_FILE` | Optional. Path of a YouTube cookies file, needed only if YouTube starts asking you to sign in |
| `ELEVENLABS_API_KEY` / `ELEVENLABS_VOICE_ID` | For `/tts`. Leave empty and `/tts` stays off |
| `JAMENDO_CLIENT_ID` | Optional. A third music source, used only when a song is found nowhere else |
| `IMAGE_API_BASE` / `IMAGE_API_KEY` | Your picture service. Leave empty and a free service is used |

> **Keep it private:** never share or commit `.env`, `STRING_SESSION` or `MONGO_URI`. Anyone with them controls the bot and the assistant account.

</details>

---

<h3 align="center">「 ᴄᴏɴᴛᴀᴄᴛ 」</h3>

<p align="center">
Built and maintained by <b>Lula Coder</b>.<br>
Need a website or a Telegram bot for your business, or have a question about this bot? Reach out:
</p>

<p align="center">
  <a href="https://www.instagram.com/mr_lulacoder"><b>ɪɴꜱᴛᴀɢʀᴀᴍ</b></a> &nbsp;·&nbsp;
  <a href="https://github.com/lula-coder02"><b>ɢɪᴛʜᴜʙ</b></a> &nbsp;·&nbsp;
  <a href="https://t.me/dr_nginx"><b>ᴛᴇʟᴇɢʀᴀᴍ</b></a> &nbsp;·&nbsp;
  <a href="https://lulacoder.xyz"><b>ᴡᴇʙꜱɪᴛᴇ</b></a>
</p>

<p align="center"><sub>© Lula Coder. All rights reserved.</sub></p>
