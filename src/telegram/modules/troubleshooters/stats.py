from stfu_tg import KeyValue, Section
from stfu_tg.doc import Element

from sophie_bot.db.models import BetaModeModel, GlobalSettings
from sophie_bot.utils.i18n import gettext as _
from src.telegram.services.application import ApplicationServices


async def beta_stats(_services: ApplicationServices, /) -> Element:
    percentage_db = await GlobalSettings.get_by_key("beta_percentage")
    percentage = percentage_db.value if percentage_db else 0

    beta_chats = await BetaModeModel.beta_mode_chats_count()
    total_chats = await BetaModeModel.find_all().count()

    calculated_percentage = int((beta_chats / total_chats) * 100) if total_chats > 0 else 0

    return Section(
        KeyValue(_("New chats Beta percentage"), f"{percentage}%"),
        KeyValue(_("Total beta chats"), f"{beta_chats}"),
        KeyValue(_("Calculated beta percentage"), f"{calculated_percentage}%"),
        title=_("Beta"),
    )
