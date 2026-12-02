# Mike X Assistant — built by Lula Coder
"""Gearscript (small-caps) text helper.

Every user-facing string in Mike X Assistant passes through fx() so the bot
speaks in one consistent small-caps style.
"""

_SMALL = {
    "a": "ᴀ", "b": "ʙ", "c": "ᴄ", "d": "ᴅ", "e": "ᴇ", "f": "ꜰ", "g": "ɢ",
    "h": "ʜ", "i": "ɪ", "j": "ᴊ", "k": "ᴋ", "l": "ʟ", "m": "ᴍ", "n": "ɴ",
    "o": "ᴏ", "p": "ᴘ", "q": "ǫ", "r": "ʀ", "s": "ꜱ", "t": "ᴛ", "u": "ᴜ",
    "v": "ᴠ", "w": "ᴡ", "x": "x", "y": "ʏ", "z": "ᴢ",
}


def fx(text) -> str:
    """Convert latin letters in *text* to Gearscript small caps."""
    if text is None:
        return ""
    out = []
    for ch in str(text):
        low = ch.lower()
        if ch.isalpha() and low in _SMALL:
            out.append(_SMALL[low])
        else:
            out.append(ch)
    return "".join(out)
