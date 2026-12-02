# Mike X Assistant — Hosting Guide

Python: **3.12** everywhere (runtime.txt, .python-version, render.yaml
aur Dockerfile sab me 3.12 hi rakha hai — bot ki libraries isi par
test hui hain).

## Sabse zaroori baat — session

Render / Heroku ki disk har restart par saaf ho jati hai. Session file
mit gayi to bot har baar fresh login karega, jo fail ho sakta hai.
Iska ilaaj: ek baar apne PC par ye chalao —

```
python make_bot_session.py
```

Jo string mile, use hosting ke env me `BOT_SESSION_STRING` naam se
daal do. Phir bot bina file ke, seedha string se login karega.
Assistant ke liye `STRING_SESSION` pehle se hi string hai, wohi chalega.
Railway / VPS / Docker par disk rehti hai, wahan string optional hai —
par daal dena hi sabse safe hai.

Env me ye bharna hai (baaki .env.example me hai):
BOT_TOKEN, API_ID, API_HASH, BOT_SESSION_STRING, STRING_SESSION,
MONGO_URI, ELEVENLABS_API_KEY, IMAGE_API_BASE, IMAGE_API_KEY

Note: bot ek hi jagah chalao — PC par chal raha ho to hosting wala
band rakho, warna dono ladenge (Telegram ek hi bot ko do jagah login
nahi karne deta sahi se).

## Render
1. Repo GitHub par daalo, Render par New > Web Service, repo chuno.
2. render.yaml khud uth jayega — build: pip install, start: python run.py.
3. Env vars me upar wale secrets bharo (sync:false wale khud puchhega).
4. Free plan 15 min me so jata hai — bot polling karta hai isliye
   aam taur par jaga rehta hai; so bhi jaye to pehle message par
   thoda late uthega. Pakka chahiye to paid worker lo.
Health check ke liye bot PORT par ek chhota sa page deta hai
("Mike X Assistant is alive") — ye apne aap hota hai, kuch karna nahi.

## Railway
1. New Project > Deploy from GitHub repo.
2. railway.json khud uth jayega (start: python run.py).
3. Variables me saare secrets bharo. Bas.

## Heroku
1. `heroku create` ke baad `git push heroku main` — app.json aur
   Procfile (worker dyno) khud uth jayenge, ffmpeg buildpack bhi.
2. Config vars me saare secrets bharo.
3. Dhyaan: web dyno nahi, worker dyno chalana hai —
   `heroku ps:scale web=0 worker=1`

## VPS (Docker — sabse pakka tareeka)
```
docker compose up -d --build
```
Bot band karne: `docker compose down` — logs: `docker compose logs -f`

## VPS (bina Docker)
```
sudo apt install -y python3.12 python3.12-venv ffmpeg
python3.12 -m venv .venv && .venv/bin/pip install -r requirements.txt
cp mike.service /etc/systemd/system/   # andar ke path apne hisaab se badlo
sudo systemctl enable --now mike
```
