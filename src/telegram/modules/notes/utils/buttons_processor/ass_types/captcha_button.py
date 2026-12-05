from babel.support import LazyProxy

from sophie_bot.utils.i18n import lazy_gettext as l_
from src.telegram.modules.notes.utils.buttons_processor.ass_types.sophie_button_abc import SophieButtonABC


class CaptchaButton(SophieButtonABC):
    button_type_names = ("welcomesecurity",)

    @staticmethod
    def needed_type() -> tuple[LazyProxy, LazyProxy]:
        return l_("Captcha Button"), l_("Captcha Buttons")

    @property
    def examples(self) -> dict[str, LazyProxy | None] | None:
        return {
            "[Button name](btnwelcomesecurity)": None,
        }
