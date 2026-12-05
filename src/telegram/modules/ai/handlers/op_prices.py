from __future__ import annotations

from aiogram import Router
from aiogram.dispatcher.event.handler import CallbackType
from aiogram.types import Message
from stfu_tg import Bold, Code, Doc, Section, Template, Title, VList

from sophie_bot.constants import AI_EMOJI
from sophie_bot.utils.i18n import gettext as _
from sophie_bot.utils.i18n import lazy_gettext as l_
from src.telegram.filters.cmd import CMDFilter
from src.telegram.filters.user_status import IsOP
from src.telegram.modules.ai.utils.models.ai_catalog import get_catalog
from src.telegram.modules.ai.utils.models.ai_model_pricing import get_model_pricing
from src.telegram.services.application import ApplicationServices
from src.telegram.utils import flags
from src.telegram.utils.handlers import SophieMessageHandler


def _format_price(price: float | None) -> str:
    if price is None:
        return "N/A"
    return f"${price:.2f}/1M"


async def op_ai_prices_handler(message: Message, *, services: ApplicationServices) -> None:
    catalog = await get_catalog(redis=services.redis)

    model_lines = []
    for model_name in sorted(catalog.models):
        input_price, output_price = await get_model_pricing(model_name, redis=services.redis)
        roles = sorted(
            f"{mode.value if mode else 'any'}:{purpose.value}"
            for (mode, purpose), name in catalog.roles.items()
            if name == model_name
        )
        model_lines.append(
            Template(
                "{name}: in {input_price}, out {output_price}{roles}",
                name=Bold(model_name),
                input_price=Code(_format_price(input_price)),
                output_price=Code(_format_price(output_price)),
                roles=Code(f" ({', '.join(roles)})") if roles else "",
            )
        )

    doc = Doc(
        Title(f"{AI_EMOJI} {_('AI Prices')}"),
        Template(_("Prices are shown as approximate USD per 1M input/output tokens.")),
        Section(VList(*model_lines) if model_lines else _("The AI catalog is empty."), title=_("Models")),
    )
    await message.reply(str(doc))


@flags.handler_help(description=l_("Lists AI catalog models with approximate input and output token prices."))
class OpAIPricesHandler(SophieMessageHandler):
    @staticmethod
    def filters() -> tuple[CallbackType, ...]:
        return CMDFilter("op_ai_prices"), IsOP(True)

    @classmethod
    def register(cls, router: Router) -> None:
        router.message.register(cls, *cls.filters())

    async def handle(self) -> None:
        await op_ai_prices_handler(self.event, services=self.services)
