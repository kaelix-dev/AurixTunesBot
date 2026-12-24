import asyncio
import re
from html import escape

from pyrogram import filters
from pyrogram.types import CallbackQuery, InlineKeyboardButton, InlineKeyboardMarkup, Message

import config
from AurixTunes import app
from AurixTunes.misc import SUDOERS
from AurixTunes.plugins.tools.stats import _get_chat_meta
from AurixTunes.utils.database import (
    get_active_chats,
    get_top_groups,
    get_top_songs,
    get_top_users,
    playstatsdb,
)
from config import BANNED_USERS

try:
    from pyrogram.enums import ButtonStyle
except ImportError:
    class ButtonStyle:
        PRIMARY = None
        SUCCESS = None
        DANGER = None

_MEDALS = ["🥇", "🥈", "🥉", "4.", "5."]


def _fmt_songs(rows):
    out = []
    for m, r in zip(_MEDALS, rows):
        t = escape(r.get("title") or "Unknown")[:42]
        u = r.get("url") or ""
        label = f'<a href="{escape(u)}">{t}</a>' if u.startswith("http") else t
        out.append(f"{m} {label} — <code>{r.get('count', 0)}</code>")
    return "\n".join(out) or "<i>ɴᴏ ᴅᴀᴛᴀ ʏᴇᴛ</i>"


async def _resolve_user(row: dict):
    uid = int(row.get("user_id", 0) or 0)
    txt = str(row.get("name") or "").strip()
    uname = row.get("username")
    needs_fetch = (uname is None) or ("<" in txt) or ("tg://user" in txt) or (not txt)
    if needs_fetch and uid:
        try:
            u = await app.get_users(uid)
            txt = (u.first_name or txt or "User").strip()
            uname = (u.username or "").strip()
            await playstatsdb.update_many(
                {"user_id": uid},
                {"$set": {"name": txt[:60], "username": uname}},
            )
        except Exception:
            if "<" in txt:
                txt = re.sub(r"<[^>]+>", "", txt).strip()
            uname = uname or ""
    clean_name = (txt or "User")[:30]
    return uid, clean_name, (uname or "").strip()


async def _fmt_users(rows):
    out = []
    resolved = await asyncio.gather(*[_resolve_user(r) for r in rows])
    for m, r, (uid, name, uname) in zip(_MEDALS, rows, resolved):
        safe_name = escape(name)
        if uname:
            link = f'<a href="https://t.me/{escape(uname)}">{safe_name}</a>'
        elif uid:
            link = f'<a href="tg://user?id={uid}">{safe_name}</a>'
        else:
            link = safe_name
        out.append(f"{m} {link} — <code>{r.get('count', 0)}</code>")
    return "\n".join(out) or "<i>ɴᴏ ᴅᴀᴛᴀ ʏᴇᴛ</i>"


def _rank_markup() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        [
            [
                InlineKeyboardButton(
                    text="🔄 ʀᴇғʀᴇsʜ",
                    callback_data="AurixRankRefresh",
                    style=ButtonStyle.SUCCESS,
                ),
                InlineKeyboardButton(
                    text="✖️ ᴄʟᴏsᴇ",
                    callback_data="close",
                    style=ButtonStyle.DANGER,
                ),
            ]
        ]
    )


async def _build_rank_text(chat_id: int, chat_title: str = "") -> str:
    c_songs, c_users = await asyncio.gather(
        get_top_songs(chat_id, 5),
        get_top_users(chat_id, 5),
    )
    c_u_txt = await _fmt_users(c_users)
    hdr = escape(chat_title or "ɢʀᴏᴜᴘ")[:36]
    return (
        f"<blockquote>🏆 <b>{hdr} • ᴛᴏᴘ ʀᴀɴᴋ</b>\n\n"
        f"🎵 <b>ᴛᴏᴘ sᴏɴɢs :</b>\n{_fmt_songs(c_songs)}\n\n"
        f"🎧 <b>ᴛᴏᴘ ʟɪsᴛᴇɴᴇʀs :</b>\n{c_u_txt}</blockquote>"
    )


async def _render_owner_group_rank(page: int = 0):
    rows = await get_top_groups(30)
    active_ids = set(await get_active_chats())
    total = len(rows)
    per_page = 6
    max_page = max(0, (total - 1) // per_page)
    page = max(0, min(page, max_page))
    chunk = rows[page * per_page : (page + 1) * per_page]

    metas = await asyncio.gather(*[_get_chat_meta(int(r["_id"])) for r in chunk])
    lines = []
    pick_btns = []
    row_buf = []
    for idx, (r, m) in enumerate(zip(chunk, metas), start=page * per_page + 1):
        medal = _MEDALS[idx - 1] if idx <= 3 else f"{idx}."
        title = escape(m["title"])[:28]
        live = " 🔊" if m["id"] in active_ids else ""
        plays = int(r.get("plays", 0))
        lines.append(f"{medal} <b>{title}</b>{live} — <code>{plays}</code> ᴘʟᴀʏꜱ")
        row_buf.append(
            InlineKeyboardButton(
                f"{idx}. {m['title'][:18]}",
                callback_data=f"OwnerRankView|{m['id']}|{page}",
                style=ButtonStyle.PRIMARY,
            )
        )
        if len(row_buf) == 2:
            pick_btns.append(row_buf)
            row_buf = []
    if row_buf:
        pick_btns.append(row_buf)

    body = "\n".join(lines) or "<i>ɴᴏ ɢʀᴏᴜᴘ ᴘʟᴀʏ ᴅᴀᴛᴀ ʏᴇᴛ</i>"
    text = (
        f"<blockquote>🏆 <b>{app.mention} • ʀᴀɴᴋ ʙʏ ɢʀᴏᴜᴘꜱ</b>\n"
        f"<i>ᴛᴀᴘ ᴀɴʏ ɢʀᴏᴜᴘ ʙᴇʟᴏᴡ ᴛᴏ ᴠɪᴇᴡ ɪᴛꜱ ᴛᴏᴘ 5 ꜱᴏɴɢꜱ & ʟɪꜱᴛᴇɴᴇʀꜱ:</i>\n\n"
        f"{body}</blockquote>"
    )
    nav = []
    if page > 0:
        nav.append(InlineKeyboardButton("◀️ ᴘʀᴇᴠ", callback_data=f"OwnerGroupRank|{page - 1}"))
    nav.append(InlineKeyboardButton("🔄", callback_data=f"OwnerGroupRank|{page}"))
    if page < max_page:
        nav.append(InlineKeyboardButton("ɴᴇxᴛ ▶️", callback_data=f"OwnerGroupRank|{page + 1}"))
    pick_btns.append(nav)
    pick_btns.append(
        [
            InlineKeyboardButton("💬 ɢʀᴏᴜᴘꜱ", callback_data="OwnerGroups|0", style=ButtonStyle.SUCCESS),
            InlineKeyboardButton("✖️ ᴄʟᴏꜱᴇ", callback_data="close", style=ButtonStyle.DANGER),
        ]
    )
    return text, InlineKeyboardMarkup(pick_btns)


@app.on_message(filters.command(["rank"]) & filters.group & ~BANNED_USERS)
async def rank_group_cmd(client, message: Message):
    text = await _build_rank_text(message.chat.id, message.chat.title or "")
    upl = _rank_markup()
    try:
        await message.reply_photo(photo=config.STATS_IMG_URL, caption=text, reply_markup=upl)
    except Exception:
        await message.reply_text(text, reply_markup=upl)


@app.on_message(filters.command(["rank"]) & filters.private & SUDOERS)
async def rank_owner_dm_cmd(client, message: Message):
    text, upl = await _render_owner_group_rank(0)
    try:
        await message.reply_photo(photo=config.STATS_IMG_URL, caption=text, reply_markup=upl)
    except Exception:
        await message.reply_text(text, reply_markup=upl)


@app.on_callback_query(filters.regex(r"^AurixRankRefresh$") & ~BANNED_USERS)
async def rank_refresh_cb(client, query: CallbackQuery):
    try:
        await query.answer("ʀᴇғʀᴇsʜᴇᴅ!", show_alert=False)
    except Exception:
        pass
    text = await _build_rank_text(query.message.chat.id, query.message.chat.title or "")
    upl = _rank_markup()
    try:
        await query.edit_message_caption(caption=text, reply_markup=upl)
    except Exception:
        try:
            await query.edit_message_text(text, reply_markup=upl)
        except Exception:
            pass


@app.on_callback_query(filters.regex(r"^OwnerGroupRank\|") & SUDOERS)
async def owner_group_rank_cb(client, query: CallbackQuery):
    try:
        await query.answer()
    except Exception:
        pass
    page = int(query.data.split("|", 1)[1])
    text, upl = await _render_owner_group_rank(page)
    try:
        await query.edit_message_caption(caption=text, reply_markup=upl)
    except Exception:
        try:
            await query.edit_message_text(text, reply_markup=upl)
        except Exception:
            pass


@app.on_callback_query(filters.regex(r"^OwnerRankView\|") & SUDOERS)
async def owner_rank_view_cb(client, query: CallbackQuery):
    try:
        await query.answer()
    except Exception:
        pass
    parts = query.data.split("|")
    cid = int(parts[1])
    back_page = int(parts[2]) if len(parts) > 2 else 0
    meta = await _get_chat_meta(cid)
    text = await _build_rank_text(cid, meta["title"])
    upl = InlineKeyboardMarkup(
        [
            [
                InlineKeyboardButton("🔄 ʀᴇғʀᴇsʜ", callback_data=f"OwnerRankView|{cid}|{back_page}", style=ButtonStyle.SUCCESS),
                InlineKeyboardButton("⬅️ ʙᴀᴄᴋ", callback_data=f"OwnerGroupRank|{back_page}", style=ButtonStyle.PRIMARY),
            ],
            [
                InlineKeyboardButton("✖️ ᴄʟᴏsᴇ", callback_data="close", style=ButtonStyle.DANGER),
            ],
        ]
    )
    try:
        await query.edit_message_caption(caption=text, reply_markup=upl)
    except Exception:
        try:
            await query.edit_message_text(text, reply_markup=upl)
        except Exception:
            pass
