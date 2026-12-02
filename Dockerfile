# Deno is yt-dlp's JavaScript runtime: without it YouTube hides
# most formats (proven live 2026-12-01 — "No supported JavaScript
# runtime could be found", then wrong / music-only audio in the
# VC). It comes from the official Deno image on Docker Hub —
# never from a GitHub download, which Railway's network refuses
# (error 618). yt-dlp-ejs in requirements.txt carries the solver
# scripts Deno runs.
FROM denoland/deno:bin AS deno

FROM python:3.12-slim

COPY --from=deno /deno /usr/local/bin/deno

# ffmpeg is needed for audio handling in voice chats.
# gcc + libc6-dev are needed at build time only: TgCrypto ships
# no prebuilt wheel for Python 3.12, so pip compiles it from
# source during the requirements install below.
RUN apt-get update \
    && apt-get install -y --no-install-recommends ffmpeg gcc libc6-dev \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY . .

CMD ["bash", "start.sh"]
