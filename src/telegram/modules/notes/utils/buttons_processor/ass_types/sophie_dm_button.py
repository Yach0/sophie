from babel.support import LazyProxy

from sophie_bot.utils.i18n import lazy_gettext as l_
from src.telegram.modules.notes.utils.buttons_processor.ass_types.sophie_button_abc import SophieButtonABC


class SophieDMButton(SophieButtonABC):
    button_type_names = ("sophieurl",)

    @staticmethod
    def needed_type() -> tuple[LazyProxy, LazyProxy]:
        return l_("Sophie DM Button"), l_("Sophie DM Buttons")

    @property
    def examples(self) -> dict[str, LazyProxy | None] | None:
        return {
            "[Button name](btnsophieurl)": None,
        }
