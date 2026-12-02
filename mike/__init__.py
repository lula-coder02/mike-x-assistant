# Mike X Assistant — handlers package. Built by Lula Coder.
"""Registers every handler module on the bot client."""
import logging

log = logging.getLogger("mike.handlers")


def register_all(bot, assistant=None):
    from . import (admin, filters, fun, image, music, start, sudo, tags,
                   utility, welcome)

    start.register(bot)
    welcome.register(bot)
    music.register(bot)
    admin.register(bot)
    filters.register(bot)
    tags.register(bot)
    utility.register(bot)
    fun.register(bot)
    image.register(bot)
    sudo.register(bot, assistant)
    log.info("all handler modules registered")
