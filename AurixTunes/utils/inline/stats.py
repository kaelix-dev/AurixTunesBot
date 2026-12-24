try:
    from pyrogram.enums import ButtonStyle
except ImportError:
    class ButtonStyle:
        PRIMARY = None
        SUCCESS = None
        DANGER = None
from pyrogram.types import InlineKeyboardButton, InlineKeyboardMarkup


def stats_buttons(_, status):
    if status:
        rows = [
            [
                InlineKeyboardButton(text=_["SA_B_2"], callback_data="bot_stats_sudo", style=ButtonStyle.PRIMARY),
                InlineKeyboardButton(text=_["SA_B_3"], callback_data="TopOverall", style=ButtonStyle.PRIMARY),
            ],
            [
                InlineKeyboardButton(text="💬 ɢʀᴏᴜᴘꜱ", callback_data="OwnerGroups|0", style=ButtonStyle.SUCCESS),
                InlineKeyboardButton(text="🏆 ɢʀᴏᴜᴘ ʀᴀɴᴋ", callback_data="OwnerGroupRank|0", style=ButtonStyle.SUCCESS),
            ],
            [
                InlineKeyboardButton(text=_["CLOSE_BUTTON"], callback_data="close", style=ButtonStyle.DANGER),
            ],
        ]
    else:
        rows = [
            [
                InlineKeyboardButton(text=_["SA_B_1"], callback_data="TopOverall", style=ButtonStyle.PRIMARY),
            ],
            [
                InlineKeyboardButton(text=_["CLOSE_BUTTON"], callback_data="close", style=ButtonStyle.DANGER),
            ],
        ]
    return InlineKeyboardMarkup(rows)


def back_stats_buttons(_):
    return InlineKeyboardMarkup(
        [
            [
                InlineKeyboardButton(text=_["BACK_BUTTON"], callback_data="stats_back", style=ButtonStyle.PRIMARY),
                InlineKeyboardButton(text=_["CLOSE_BUTTON"], callback_data="close", style=ButtonStyle.DANGER),
            ],
        ]
    )
