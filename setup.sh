#!/usr/bin/env bash
# Mike X Assistant — Fedora setup. Built by Lula Coder.
# Target: Fedora 44, Linux x86_64, Python 3.12.
set -e

echo "==> System packages (ffmpeg is required for voice-chat streaming)"
sudo dnf install -y ffmpeg python3.12 python3.12-devel gcc 2>/dev/null || \
sudo dnf install -y ffmpeg python3 gcc

PY=python3.12
command -v $PY >/dev/null 2>&1 || PY=python3

echo "==> Creating virtual environment with $PY ($($PY --version))"
$PY -m venv .venv
source .venv/bin/activate

echo "==> Installing Python packages (all wheels, Python 3.12)"
pip install --upgrade pip
pip install -r requirements.txt

echo "==> Done. Next:"
echo "    cp .env.example .env   # fill in your values"
echo "    source .venv/bin/activate"
echo "    python run.py"
