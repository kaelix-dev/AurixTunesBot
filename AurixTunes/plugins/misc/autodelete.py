import asyncio

from pyrogram import filters
from pyrogram.types import Message

from AurixTunes import app

_AURIX_CMDS = [
    # Playback
    "play", "vplay", "cplay", "cvplay",
    "playforce", "vplayforce", "cplayforce", "cvplayforce",
    # Controls
    "pause", "cpause", "resume", "cresume",
    "skip", "cskip", "next", "cnext",
    "stop", "end", "cstop", "cend",
    "queue", "cqueue", "player", "cplayer",
    # Audio FX
    "loop", "cloop", "seek", "cseek", "seekback", "cseekback",
    "speed", "cspeed", "playback", "cplayback", "shuffle", "cshuffle",
    # Group & Info
    "channelplay", "playmode", "auth", "unauth", "authusers", "authlist",
    "reload", "admincache", "reboot", "settings", "setting",
    "lang", "setlang", "language", "ping", "stats", "gstats", "rank",
    "help", "privacy",
    # Owner & Sudo
    "platforms", "platform", "pmode", "setcookies", "checkcookies",
    "maintenance", "logger", "autoend", "broadcast",
    "gban", "ungban", "gbannedusers", "block", "unblock", "blockedusers",
    "blacklistchat", "whitelistchat", "blacklistedchat",
    "sudo", "addsudo", "delsudo", "sudoers",
    "activevc", "activevoice", "activevideo", "speedtest", "restart", "logs",
]


@app.on_message(
    filters.command(_AURIX_CMDS, prefixes=["/", "!", ".", "#"]) & filters.group,
    group=99,
)
async def _auto_delete_cmd(_, message: Message):
    async def _del():
        await asyncio.sleep(1.5)
        try:
            await message.delete()
        except Exception:
            pass

    asyncio.create_task(_del())
