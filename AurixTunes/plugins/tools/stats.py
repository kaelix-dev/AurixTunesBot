import asyncio
import time
from html import escape
import platform
from sys import version as pyver

import psutil
from pyrogram import __version__ as pyrover
from pyrogram import filters
from pyrogram.errors import MessageIdInvalid
from pyrogram.types import CallbackQuery, InlineKeyboardButton, InlineKeyboardMarkup, InputMediaPhoto, Message
try:
    from pytgcalls import __version__ as pytgver
except ImportError:
    pytgver = "2.x"

import config
from AurixTunes import app
from AurixTunes.core.userbot import assistants
from AurixTunes.misc import SUDOERS, mongodb
from AurixTunes.plugins import ALL_MODULES
from AurixTunes.utils.database import get_active_chats, get_served_chats, get_served_users, get_sudoers, is_autoend, is_autoleave
from AurixTunes.utils.decorators.language import language, languageCB
from AurixTunes.utils.inline.stats import back_stats_buttons, stats_buttons
from config import BANNED_USERS


@app.on_message(filters.command(["stats", "gstats"]) & (filters.group | (filters.private & SUDOERS)) & ~BANNED_USERS)
@language
async def stats_global(client, message: Message, _):
    upl = stats_buttons(_, True if message.from_user.id in SUDOERS else False)
    await message.reply_photo(
        photo=config.STATS_IMG_URL,
        caption=_["gstats_2"].format(app.mention),
        reply_markup=upl,
    )


@app.on_callback_query(filters.regex("stats_back") & ~BANNED_USERS)
@languageCB
async def home_stats(client, CallbackQuery, _):
    upl = stats_buttons(_, True if CallbackQuery.from_user.id in SUDOERS else False)
    await CallbackQuery.edit_message_text(
        text=_["gstats_2"].format(app.mention),
        reply_markup=upl,
    )


@app.on_callback_query(filters.regex("TopOverall") & ~BANNED_USERS)
@languageCB
async def overall_stats(client, CallbackQuery, _):
    await CallbackQuery.answer()
    upl = back_stats_buttons(_)
    try:
        await CallbackQuery.answer()
    except:
        pass
    await CallbackQuery.edit_message_text(_["gstats_1"].format(app.mention))
    served_chats = len(await get_served_chats())
    served_users = len(await get_served_users())
    text = _["gstats_3"].format(
        app.mention,
        len(assistants),
        len(BANNED_USERS),
        served_chats,
        served_users,
        len(ALL_MODULES),
        len(SUDOERS),
        await is_autoend(),
        config.DURATION_LIMIT_MIN,
        await is_autoleave()  
    )
    med = InputMediaPhoto(media=config.STATS_IMG_URL, caption=text)
    try:
        await CallbackQuery.edit_message_media(media=med, reply_markup=upl)
    except MessageIdInvalid:
        await CallbackQuery.message.reply_photo(
            photo=config.STATS_IMG_URL, caption=text, reply_markup=upl
        )


@app.on_callback_query(filters.regex("bot_stats_sudo"))
@languageCB
async def bot_stats(client, CallbackQuery, _):
    if CallbackQuery.from_user.id not in SUDOERS:
        return await CallbackQuery.answer(_["gstats_4"], show_alert=True)
    upl = back_stats_buttons(_)
    try:
        await CallbackQuery.answer()
    except:
        pass
    await CallbackQuery.edit_message_text(_["gstats_1"].format(app.mention))
    p_core = psutil.cpu_count(logical=False)
    t_core = psutil.cpu_count(logical=True)
    ram = str(round(psutil.virtual_memory().total / (1024.0**3))) + " ɢʙ"
    try:
        cpu_freq = psutil.cpu_freq().current
        if cpu_freq >= 1000:
            cpu_freq = f"{round(cpu_freq / 1000, 2)}ɢʜᴢ"
        else:
            cpu_freq = f"{round(cpu_freq, 2)}ᴍʜᴢ"
    except:
        cpu_freq = "3.00ɢʜᴢ"
    hdd = psutil.disk_usage("/")
    total = hdd.total / (1024.0**3)
    used = hdd.used / (1024.0**3)
    free = hdd.free / (1024.0**3)
    call = await mongodb.command("dbstats")
    datasize = call["dataSize"] / 1024
    storage = call["storageSize"] / 1024
    served_chats = len(await get_served_chats())
    served_users = len(await get_served_users())
    text = _["gstats_5"].format(
        app.mention,
        len(ALL_MODULES),
        platform.system(),
        ram,
        p_core,
        t_core,
        cpu_freq,
        pyver.split()[0],
        pyrover,
        pytgver,
        str(total)[:4],
        str(used)[:4],
        str(free)[:4],
        served_chats,
        served_users,
        len(BANNED_USERS),
        len(await get_sudoers()),
        str(datasize)[:6],
        storage,
        call["collections"],
        call["objects"],
    )
    med = InputMediaPhoto(media=config.STATS_IMG_URL, caption=text)
    try:
        await CallbackQuery.edit_message_media(media=med, reply_markup=upl)
    except MessageIdInvalid:
        await CallbackQuery.message.reply_photo(
            photo=config.STATS_IMG_URL, caption=text, reply_markup=upl
        )


_CHAT_META_CACHE = {}
_CHAT_META_TTL = 600


async def _get_chat_meta(cid: int) -> dict:
    now = time.time()
    cached = _CHAT_META_CACHE.get(cid)
    if cached and (now - cached[0]) < _CHAT_META_TTL:
        return cached[1]
    meta = {"id": cid, "title": str(cid), "username": "", "members": 0}
    try:
        ch = await app.get_chat(cid)
        meta["title"] = (getattr(ch, "title", None) or str(cid)).strip()
        meta["username"] = getattr(ch, "username", None) or ""
        meta["members"] = int(getattr(ch, "members_count", 0) or 0)
    except Exception:
        pass
    _CHAT_META_CACHE[cid] = (now, meta)
    return meta


async def _render_owner_groups(page: int = 0):
    chats = await get_served_chats()
    active_ids = set(await get_active_chats())
    cids = [int(c["chat_id"]) for c in chats if c.get("chat_id")]
    # Sort active VC groups first
    cids.sort(key=lambda x: (0 if x in active_ids else 1, x))
    total = len(cids)
    per_page = 8
    max_page = max(0, (total - 1) // per_page)
    page = max(0, min(page, max_page))
    chunk = cids[page * per_page : (page + 1) * per_page]

    metas = await asyncio.gather(*[_get_chat_meta(cid) for cid in chunk])
    lines = []
    for idx, m in enumerate(metas, start=page * per_page + 1):
        title = escape(m["title"])[:32]
        if m["username"]:
            label = f'<a href="https://t.me/{escape(m["username"])}">{title}</a>'
        else:
            label = f"<b>{title}</b>"
        live = " 🔊" if m["id"] in active_ids else ""
        mem = f" • <code>{m['members']}</code>" if m["members"] else ""
        lines.append(f"<b>{idx}.</b> {label}{live}{mem}\n   └ <code>{m['id']}</code>")

    body = "\n".join(lines) or "<i>ɴᴏ ɢʀᴏᴜᴘꜱ ғᴏᴜɴᴅ</i>"
    text = (
        f"<blockquote>💬 <b>{app.mention} • ꜱᴇʀᴠᴇᴅ ɢʀᴏᴜᴘꜱ ({total})</b>\n"
        f"🔊 <b>ᴀᴄᴛɪᴠᴇ ᴠᴄ :</b> <code>{len(active_ids)}</code> • <b>ᴘᴀɢᴇ :</b> <code>{page + 1}/{max_page + 1}</code>\n\n"
        f"{body}</blockquote>"
    )
    nav = []
    if page > 0:
        nav.append(InlineKeyboardButton("◀️ ᴘʀᴇᴠ", callback_data=f"OwnerGroups|{page - 1}"))
    nav.append(InlineKeyboardButton("🔄", callback_data=f"OwnerGroups|{page}"))
    if page < max_page:
        nav.append(InlineKeyboardButton("ɴᴇxᴛ ▶️", callback_data=f"OwnerGroups|{page + 1}"))
    btns = [
        nav,
        [
            InlineKeyboardButton("🏆 ɢʀᴏᴜᴘ ʀᴀɴᴋ", callback_data="OwnerGroupRank|0"),
            InlineKeyboardButton("⬅️ ꜱᴛᴀᴛꜱ", callback_data="stats_back"),
        ],
        [InlineKeyboardButton("✖️ ᴄʟᴏꜱᴇ", callback_data="close")],
    ]
    return text, InlineKeyboardMarkup(btns)


@app.on_message(filters.command(["chats", "groups"]) & SUDOERS)
async def owner_chats_cmd(client, message: Message):
    wait = await message.reply_text("<blockquote>🔎 <b>ʟᴏᴀᴅɪɴɢ ɢʀᴏᴜᴘꜱ...</b></blockquote>")
    text, upl = await _render_owner_groups(0)
    try:
        await wait.delete()
    except Exception:
        pass
    try:
        await message.reply_photo(photo=config.STATS_IMG_URL, caption=text, reply_markup=upl)
    except Exception:
        await message.reply_text(text, reply_markup=upl)


@app.on_callback_query(filters.regex(r"^OwnerGroups\|") & SUDOERS)
async def owner_groups_cb(client, query: CallbackQuery):
    try:
        await query.answer()
    except Exception:
        pass
    page = int(query.data.split("|", 1)[1])
    text, upl = await _render_owner_groups(page)
    try:
        await query.edit_message_caption(caption=text, reply_markup=upl)
    except Exception:
        try:
            await query.edit_message_text(text, reply_markup=upl)
        except Exception:
            pass
