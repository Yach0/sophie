from ass_tg.entities import ArgEntities
from babel.support import LazyProxy

from sophie_bot.utils.i18n import lazy_gettext as l_
from src.telegram.modules.notes.utils.buttons_processor.ass_types.sophie_button_abc import (
    AssButtonData,
    SophieButtonABC,
)


class NoteButton(SophieButtonABC):
    button_type_names = ("note", "#")

    @staticmethod
    def needed_type() -> tuple[LazyProxy, LazyProxy]:
        return l_("Note Button"), l_("Note Buttons")

    @property
    def examples(self) -> dict[str, LazyProxy | None] | None:
        return {
            "[Button name](btnnote:note_name)": None,
        }

    def check(self, text: str, entities: ArgEntities) -> bool:
        if not self.check_markdown_link(text, entities):
            return False

        if self._link_data.startswith("#"):
            return True

        return super().check(text, entities)

    async def parse(self, text: str, offset: int, entities: ArgEntities) -> tuple[int, AssButtonData[str]]:
        if self._link_data.startswith("#"):
            length, (link_name, link_data) = await self.parse_markdown_link(text, offset, entities)

            raw_arg = link_data[1:]
            arg = raw_arg
            same_row = False

            for suffix in self.same_row_suffixes:
                if raw_arg.endswith(":" + suffix):
                    same_row = True
                    arg = raw_arg[: -len(suffix) - 1]
                    break

            return length, AssButtonData(button_type="#", title=link_name, arguments=(arg,), same_row=same_row)

        return await super().parse(text, offset, entities)
