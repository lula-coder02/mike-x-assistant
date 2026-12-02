# Mike X Assistant — built by Lula Coder
"""Inline keyboards with Telegram coloured button styles.

Telegram Bot API supports a `style` on inline buttons:
primary (blue), success (green), danger (red). Not every client/library
build accepts it, so btn() tries with the style first and silently strips
it if the constructor rejects it — the button always renders.
"""
from pyrogram import enums
from pyrogram.types import InlineKeyboardButton, InlineKeyboardMarkup

PRIMARY = "primary"
SUCCESS = "success"
DANGER = "danger"

# Kurigram's InlineKeyboardButton.style expects a pyrogram.enums.ButtonStyle
# member, NOT a Bot-API string. Passing "primary"/"success"/"danger" as a
# plain string is silently accepted by the constructor, but write() compares
# it against the enum members, so every bg_* flag came out False and the
# colour was lost on the wire (bug found 2026-11-24). Map names -> enum here.
_STYLE_MAP = {
    PRIMARY: enums.ButtonStyle.PRIMARY,
    SUCCESS: enums.ButtonStyle.SUCCESS,
    DANGER: enums.ButtonStyle.DANGER,
    "default": enums.ButtonStyle.DEFAULT,
}


def _to_enum(style):
    if style is None:
        return None
    if isinstance(style, enums.ButtonStyle):
        return style
    return _STYLE_MAP.get(str(style).lower())


def btn(text, callback_data=None, url=None, style=None, **kw):
    """Create a button, keeping the colour style when supported."""
    args = dict(text=text)
    if callback_data is not None:
        args["callback_data"] = callback_data
    if url is not None:
        args["url"] = url
    args.update(kw)
    enum_style = _to_enum(style)
    if enum_style is not None:
        try:
            return InlineKeyboardButton(style=enum_style, **args)
        except TypeError:
            pass  # library build without style support -> plain button
    return InlineKeyboardButton(**args)


def markup(rows):
    return InlineKeyboardMarkup(rows)
