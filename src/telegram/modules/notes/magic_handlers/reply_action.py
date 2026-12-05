from typing import Any

from aiogram.types import CallbackQuery, Message
from stfu_tg import Bold, Button, ButtonRow, Buttons, Doc, Italic, PreformattedHTML, Section, Template, Title
from stfu_tg.doc import Element

from sophie_bot.db.models.notes import Saveable
from sophie_bot.utils.i18n import gettext as _
from sophie_bot.utils.i18n import lazy_gettext as l_
from src.telegram.modules.notes.utils.parse import parse_saveable
from src.telegram.modules.notes.utils.send import SaveableDelivery, send_saveable
from src.telegram.modules.utils_.action_config_wizard import ActionWizardSetting, ActionWizardSpec
from src.telegram.modules.utils_.common_try import common_try
from src.telegram.shared.actions import ActionDefinition, ActionResult, ModernActionABC, mark_action_completed


async def set_reply_text(event: Message | CallbackQuery, data: dict[str, Any]) -> Saveable:
    if isinstance(event, CallbackQuery):
        raise TypeError("This handlers setup_confirm can only be used with messages")

    return await parse_saveable(
        event,
        event.html_text,
        bot=data["services"].bot,
    )


async def reply_action_setup_message(_event: Message | CallbackQuery, _data: dict[str, Any]) -> Element:
    return Doc(
        _("Now, please type the text you want to automatically send."),
        Buttons(
            ButtonRow(
                Button(_("Markup help"), url="https://google.com"),
            )
        ),
    )


def build_action_wizard_specs() -> dict[str, ActionWizardSpec]:
    return {
        REPLY_ACTION.name: ActionWizardSpec(
            interactive_setup=ActionWizardSetting(
                title=l_("Reply to message"),
                setup_message=reply_action_setup_message,
                setup_confirm=set_reply_text,
            ),
            settings=lambda _data: {
                "reply_text": ActionWizardSetting(
                    title=l_("Change reply text"),
                    icon="💬",
                    setup_message=reply_action_setup_message,
                    setup_confirm=set_reply_text,
                )
            },
        )
    }


REPLY_ACTION = ActionDefinition[Saveable](
    name="reply",
    icon="💭",
    title=l_("Reply to message"),
    data_object=Saveable,
    allow_warns=True,
    has_interactive_setup=True,
)


class ReplyModernAction(ModernActionABC[Saveable]):
    definition = REPLY_ACTION

    @staticmethod
    def description(data: Saveable) -> Element | str:
        if data.text:
            return Section(Italic(data.text), title=_("Replies to the message with"), title_underline=False)

        return _("Replies to the message")

    async def handle(self, message: Message, data: dict, filter_data: Saveable) -> ActionResult | None:
        title = Bold(Title(Template("🪄 {text}", text=_("Reply"))))
        if filter_data.buttons or filter_data.file or filter_data.files or filter_data.rich_message is not None:
            sent_messages: list[Message] = []
            delivery = SaveableDelivery()
            await common_try(
                send_saveable(
                    message,
                    message.chat.id,
                    filter_data,
                    title=title,
                    reply_to=message.message_id,
                    owner_chat_tid=data["context"].connection.db_model.tid,
                    collect_sent=sent_messages,
                    bot=data["services"].bot,
                    delivery=delivery,
                )
            )
            if delivery.completed:
                mark_action_completed(data)
            return sent_messages

        mark_action_completed(data, deferred=True)
        return Doc(
            title,
            PreformattedHTML(filter_data.text),
        )
