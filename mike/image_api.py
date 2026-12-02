# Mike X Assistant — built by Lula Coder
"""Pluggable image generation for Mike X Assistant.

Custom API contract (set IMAGE_API_BASE / IMAGE_API_KEY in .env):
    POST {BASE}/generate  {"prompt": "..."}
        -> {"url": "https://.../image.jpg"}  or a raw image body

Fallback (no key, no config): Pollinations —
    https://image.pollinations.ai/prompt/<url-encoded prompt>
returns a generated image directly, so /img works out of the box.
"""
import logging
import urllib.parse

import httpx

from . import config

log = logging.getLogger("mike.image_api")


REPLICATE_MODEL = "black-forest-labs/flux-schnell"


async def _openrouter_image(prompt: str):
    """Generate with OpenRouter's image models.

    OpenRouter serves image models through chat completions: send the
    prompt with modalities [image, text] and the picture comes back in
    the reply as a base64 data URL — decoded here into an in-memory
    file, since Telegram cannot fetch data URLs.
    """
    import base64
    import io

    base = config.IMAGE_API_BASE.rstrip("/") or "https://openrouter.ai/api/v1"
    headers = {"Authorization": f"Bearer {config.IMAGE_API_KEY.strip()}",
               "Content-Type": "application/json"}
    async with httpx.AsyncClient(timeout=120) as http:
        r = await http.post(
            f"{base}/chat/completions", headers=headers,
            json={"model": getattr(config, "IMAGE_MODEL",
                                   "google/gemini-2.5-flash-image"),
                  "messages": [{"role": "user", "content": prompt}],
                  "modalities": ["image", "text"]})
        if r.status_code != 200:
            raise ValueError(f"OpenRouter {r.status_code}: {r.text[:200]}")
        data = r.json()
    msg = ((data.get("choices") or [{}])[0].get("message") or {})
    data_url = ""
    for img in msg.get("images") or []:
        data_url = ((img.get("image_url") or {}).get("url")
                    or img.get("url") or "")
        if data_url:
            break
    if not data_url:
        content = msg.get("content")
        if isinstance(content, list):
            for part in content:
                if isinstance(part, dict):
                    data_url = ((part.get("image_url") or {}).get("url")
                                or part.get("url") or "")
                    if data_url:
                        break
    if not data_url.startswith("data:image"):
        raise ValueError("OpenRouter returned no image")
    head, b64 = data_url.split(",", 1)
    buf = io.BytesIO(base64.b64decode(b64))
    buf.name = "image.png" if "png" in head else "image.jpg"
    buf.seek(0)
    return buf


async def _replicate_image(prompt: str) -> str:
    """Generate with the real Replicate API.

    Replicate has no /generate endpoint (that path 404s): official
    models run through POST /v1/models/<model>/predictions with a
    Bearer key; 'Prefer: wait' blocks until the image is ready, with
    a short poll as backup.
    """
    import asyncio

    headers = {"Authorization": f"Bearer {config.IMAGE_API_KEY.strip()}",
               "Content-Type": "application/json", "Prefer": "wait"}
    url = f"https://api.replicate.com/v1/models/{REPLICATE_MODEL}/predictions"
    async with httpx.AsyncClient(timeout=120) as http:
        r = await http.post(url, headers=headers,
                            json={"input": {"prompt": prompt,
                                            "aspect_ratio": "1:1",
                                            "output_format": "jpg"}})
        if r.status_code != 201:
            raise ValueError(f"Replicate {r.status_code}: {r.text[:200]}")
        data = r.json()
        for _ in range(30):
            if data.get("status") == "succeeded":
                out = data.get("output") or []
                if out:
                    return str(out[0] if isinstance(out, list) else out)
                break
            if data.get("status") in ("failed", "canceled"):
                raise ValueError(f"Replicate generation {data.get('status')}: "
                                 f"{data.get('error') or ''}")
            get_url = (data.get("urls") or {}).get("get")
            if not get_url:
                break
            await asyncio.sleep(2)
            r = await http.get(get_url, headers=headers)
            r.raise_for_status()
            data = r.json()
    raise ValueError("Replicate returned no image url")


async def generate_image(prompt: str) -> str:
    """Return a URL (or downloadable source) for a generated image."""
    prompt = prompt.strip()
    if not prompt:
        raise ValueError("empty prompt")
    # An API route counts only when BOTH base and key are filled in —
    # a base with an empty key used to crash on an illegal
    # 'Bearer ' header; now it simply falls back to the free route.
    base = (config.IMAGE_API_BASE or "").strip()
    key = (config.IMAGE_API_KEY or "").strip()
    if base and key and "openrouter" in base:
        return await _openrouter_image(prompt)
    if base and key and "replicate" in base:
        return await _replicate_image(prompt)
    if base and key:
        base = config.IMAGE_API_BASE.rstrip("/")
        headers = {}
        if config.IMAGE_API_KEY:
            headers["Authorization"] = f"Bearer {config.IMAGE_API_KEY}"
        async with httpx.AsyncClient(timeout=60) as http:
            r = await http.post(f"{base}/generate",
                                json={"prompt": prompt}, headers=headers)
            r.raise_for_status()
            if r.headers.get("content-type", "").startswith("image/"):
                return r.url and str(r.url) or ""
            data = r.json()
            for key in ("url", "image", "image_url", "output"):
                if isinstance(data, dict) and data.get(key):
                    val = data[key]
                    return str(val[0] if isinstance(val, list) else val)
        raise ValueError("image API returned no image url")
    # Free fallback — no key required.
    q = urllib.parse.quote(prompt)
    return f"https://image.pollinations.ai/prompt/{q}?width=1024&height=1024&nologo=true"
