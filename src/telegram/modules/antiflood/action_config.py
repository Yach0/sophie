from __future__ import annotations

from aiogram import F
from aiogram.dispatcher.event.handler import CallbackType

from sophie_bot.constants import ANTIFOOD_MAX_ACTIONS
from sophie_bot.db.models.antiflood import AntifloodModel
from sophie_bot.utils.i18n import lazy_gettext as l_
from src.telegram.filters.admin_rights import UserRestricting
from src.telegram.filters.cmd import CMDFilter
from src.telegram.modules.utils_.action_config_wizard import (
    ActionWizardCallbackHandler,
    ActionWizardInputCleanupHandler,
    ActionWizardInputHandler,
    ActionWizardStartHandler,
    model_action_wizard,
)
from src.telegram.modules.utils_.wizard import WizardCallback, WizardFSM, WizardScopeFilter
from src.telegram.shared.actions import ActionDefinition
from src.telegram.utils import flags


def antiflood_action_filter(action: ActionDefinition) -> bool:
    return action.as_flood


ANTIFLOOD_ACTION_WIZARD = model_action_wizard(
    model_loader=AntifloodModel.get_by_chat_iid,
    attribute="actions",
    scope="antiflood_action",
    title=l_("Antiflood Action Configuration"),
    done_message=l_("Antiflood action configured successfully!"),
    max_actions=ANTIFOOD_MAX_ACTIONS,
    action_filter=antiflood_action_filter,
)


@flags.handler_help(description=l_("Configures actions triggered by antiflood protection."))
class AntifloodActionWizard(ActionWizardStartHandler):
    wizard = ANTIFLOOD_ACTION_WIZARD

    @staticmethod
    def filters() -> tuple[CallbackType, ...]:
        return (
            CMDFilter(("antiflood_action",)),
            UserRestricting(admin=True),
        )


class AntifloodActionCallback(ActionWizardCallbackHandler):
    wizard = ANTIFLOOD_ACTION_WIZARD

    @staticmethod
    def filters() -> tuple[CallbackType, ...]:
        return (
            WizardCallback.filter(F.scope == "antiflood_action"),
            UserRestricting(admin=True),
        )


class AntifloodActionInput(ActionWizardInputHandler):
    wizard = ANTIFLOOD_ACTION_WIZARD

    @staticmethod
    def filters() -> tuple[CallbackType, ...]:
        return (
            WizardFSM.interactive_input,
            WizardScopeFilter("antiflood_action"),
            UserRestricting(admin=True),
        )


class AntifloodActionInputCleanup(ActionWizardInputCleanupHandler):
    wizard = ANTIFLOOD_ACTION_WIZARD

    @staticmethod
    def filters() -> tuple[CallbackType, ...]:
        return (
            WizardFSM.interactive_input,
            WizardScopeFilter("antiflood_action"),
        )


__all__ = [
    "ANTIFLOOD_ACTION_WIZARD",
    "AntifloodActionCallback",
    "AntifloodActionInput",
    "AntifloodActionInputCleanup",
    "AntifloodActionWizard",
]
