from enum import StrEnum

from aiogram.filters.callback_data import CallbackData
from aiogram.types import InlineKeyboardButton, InlineKeyboardMarkup

from sophie_bot.utils.i18n import gettext as _


class ReportAction(StrEnum):
    WARN = "warn"
    MUTE = "mute"
    BAN = "ban"


class ReportActionCallback(CallbackData, prefix="report_action"):
    action: ReportAction
    user_tid: int


def report_action_keyboard(user_tid: int, *, can_mute: bool) -> InlineKeyboardMarkup:
    labels = [(ReportAction.WARN, _("Warn"))]
    if can_mute:
        labels.append((ReportAction.MUTE, _("Mute")))
    labels.append((ReportAction.BAN, _("Ban")))
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(
                    text=label, callback_data=ReportActionCallback(action=action, user_tid=user_tid).pack()
                )
                for action, label in labels
            ]
        ]
    )
