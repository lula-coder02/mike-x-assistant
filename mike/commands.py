# Mike X Assistant — built by Lula Coder
"""Canonical command registry for Mike X Assistant (menu + help)."""

MENU_COMMANDS = [
    "start", "help", "all_cmds", "bug",
    "play", "vplay", "pause", "resume", "skip", "stop", "end", "queue",
    "player", "shuffle", "loop", "seek", "seekback", "speed", "playmode",
    "channelplay",
    "ban", "unban", "kick", "mute", "unmute", "promote", "demote", "del",
    "purge", "zombies", "adminlist", "owner", "report",
    "auth", "unauth", "blacklist", "unblacklist", "reload", "autoapprove",
    "rtag", "rtag_emoji", "rstop", "gntag", "gmtag", "gmstop", "utag",
    "stopmention", "admintag", "vctag", "greet_tag", "greet_tag_stop",
    "rtag_assistant", "rtag_assistant_stop", "gntag_assistant",
    "gmtag_assistant", "gmtag_assistant_stop", "utag_assistant",
    "utag_assistant_stop", "greet_tag_assistant", "greet_tag_assistant_stop",
    "id", "info", "lang", "ping", "alive", "attack", "stopattack",
    "afk", "afkdel", "tr", "tts",
    "slap", "punch", "hug", "kiss", "dance", "couples", "ship",
    "img", "imagine", "generate", "welcome", "setwelcome",
    "filter", "filters", "delfilter", "clearfilters", "stopall",
]

HELP_ONLY_COMMANDS = [
    # owner-only commands stay out of the public menu
    "protect", "unprotect",
    "delstring", "setstring", "stringstatus",
    "stats", "stats_group", "stats_user", "user_join",
    "sudolist", "ac", "activevc", "broadcast", "eval", "logs", "logger",
    "restart", "addsudo", "rmsudo", "requestlog",
    "accept_all", "reject_all",
    # low-use fun fillers: still work, just not in the menu
    "q", "st", "stickerid", "tiny", "sg", "runs", "roll", "toss",
    "insult", "yes", "no", "shrug", "decide", "react", "shout", "weebify",
]

ALL_COMMANDS = MENU_COMMANDS + [c for c in HELP_ONLY_COMMANDS
                                if c not in MENU_COMMANDS]

DESCRIPTIONS = {
    "start": "start the bot", "help": "help and commands",
    "play": "play a song in voice chat", "vplay": "play a video in voice chat",
    "img": "generate an image from a prompt",
    "imagine": "generate an image from a prompt",
    "generate": "generate an image from a prompt",
    "ping": "check bot speed", "alive": "check the bot is alive",
    "stats": "groups, admin groups and dm user counts (owner)",
    "stats_group": "list all groups with invite links (owner)",
    "stats_user": "list all dm users with profile links (owner)",
    "user_join": "main channel subscribers + tracked joins list (owner)",
    "attack": "reply to a message and attack it with your set messages",
    "stopattack": "stop a running attack in this group",
    "protect": "owner: protect a user from attacks (reply or tag)",
    "unprotect": "owner: remove a user's attack protection",
    "delstring": "owner: delete the assistant string session and restart",
    "setstring": "owner: set a new assistant string session (DM)",
    "stringstatus": "owner: is a string saved, is the assistant running",
    "queue": "show the music queue", "skip": "skip the current track",
    "stop": "stop playback and clear the queue",
    "end": "end playback and leave the voice chat",
    "auth": "promote a user so bot commands work for them",
    "unauth": "remove a user's promotion",
    "blacklist": "blacklist a user from the bot in this group",
    "unblacklist": "remove a user from the blacklist",
    "reload": "reload the group's admin cache",
    "autoapprove": "toggle auto-approve of join requests",
    "couples": "today's spotlight duo for the group",
    "ship": "ship yourself with a user and see the match %",
    "filter": "save a keyword auto-reply in this chat",
    "filters": "list this chat's filters",
    "delfilter": "remove one filter",
    "clearfilters": "remove all filters in this chat",
    "stopall": "stop all filters in this chat",
}
