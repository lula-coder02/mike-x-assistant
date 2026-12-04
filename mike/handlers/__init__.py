# Mike X Assistant — handlers package. Built by Lula Coder.
"""Registers every handler module on the bot client."""
import logging

log = logging.getLogger("mike.handlers")


def register_all(bot, assistant=None):
    from . import (admin, attack, dmnotice, filters, fun, image, music,
                   session, start, stats, sudo, tags, userjoin, utility,
                   welcome)

    start.register(bot)
    welcome.register(bot)
    music.register(bot)
    admin.register(bot)
    filters.register(bot)
    tags.register(bot)
    utility.register(bot)
    stats.register(bot)
    userjoin.register(bot)
    attack.register(bot)
    fun.register(bot)
    image.register(bot)
    sudo.register(bot, assistant)
    session.register(bot)
    dmnotice.register(bot)
    log.info("all handler modules registered")
