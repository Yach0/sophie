from collections.abc import Mapping, Sequence
from pathlib import Path

from stfu_tg import BlockQuote, Doc, HList, Italic, Template, Title, Url
from stfu_tg.doc import Element
from stfu_tg.md.table import TableMD

from sophie_bot.utils.i18n import LazyProxy
from src.shared.services.i18n import i18n
from src.shared.utils.logger import log
from src.telegram.modules.help.utils.extract_info import (
    HandlerHelp,
    ModuleHelp,
    get_aliased_cmds,
)
from src.telegram.modules.help.utils.format_help import (
    format_cmd,
    format_cmd_args,
    group_handlers,
)
from src.telegram.modules.locks.handlers.lockable import build_lockable_sections

wiki_modules = Path("./wiki_docs/modules")
human_pages = Path("./docs/modules")


class ModuleWikiPage:
    # TODO: Use this for /help as well
    __slots__ = (
        "help_modules",
        "module",
        "name",
    )

    def __init__(
        self,
        name: str,
        module: ModuleHelp,
        help_modules: Mapping[str, ModuleHelp],
    ) -> None:
        self.name = name
        self.module = module
        self.help_modules = help_modules

    @staticmethod
    def _table_row(handler: HandlerHelp) -> tuple[Element, Element, LazyProxy | str, Element]:
        remarks = HList(divider=", ")

        if handler.only_chats:
            remarks.append(Italic("Only in groups"))

        if handler.group is not None:
            if handler.only_pm:
                remarks.append(Italic("PM-only"))
            if handler.only_admin:
                remarks.append(Italic("Only admins"))

        if handler.disableable:
            remarks.append(Italic("Disable-able"))

        return (
            HList(
                *(format_cmd(cmd) for cmd in handler.cmds),
            ),
            format_cmd_args(handler.args, as_code=True) if handler.args else "-",
            handler.description or "-",
            remarks,
        )

    def _table(self, handlers: Sequence[HandlerHelp]):
        return TableMD(
            ("Commands", "Arguments", "Description", "Remarks"), *(self._table_row(handler) for handler in handlers)
        )

    def _generate_frontmatter(self) -> str:
        with i18n.context(), i18n.use_locale("en_US"):
            text = "---"
            text += "\n" + f"title: {self.module.name}"
            text += "\n" + f"icon: {self.module.icon}"
            text += "\n" + "---\n"
        return text

    def _generate_module_info(self) -> str:
        with i18n.context(), i18n.use_locale("en_US"):
            doc = Doc(
                Title(self.module.description, level=3) if self.module.description else None,
                BlockQuote(self.module.info) if self.module.info else None,
                # Commands groups
                Title("Available commands", level=2),
                *(
                    Title(title, level=3) + self._table(handlers) + "{.card-view-on-mobile}"
                    for title, handlers in group_handlers(self.module.handlers)
                ),
                # Aliased commands
                *(
                    Title(
                        Template(
                            "Aliased commands from {module}",
                            module=Url(
                                f"{self.help_modules[mod_name].icon} {self.help_modules[mod_name].name}",
                                mod_name,
                            ),
                        ),
                        level=3,
                    )
                    + self._table(handlers)
                    for mod_name, handlers in get_aliased_cmds(
                        self.help_modules,
                        self.name,
                    ).items()
                ),
            )

            return doc.to_md()

    def _generate_generated_appendix(self) -> str:
        with i18n.context(), i18n.use_locale("en_US"):
            if self.name != "locks":
                return ""

            return (
                "\n---\n"
                + Doc(
                    Title("Lockable types", level=2),
                    "The list below is generated from the same source used by /lockable.",
                    *build_lockable_sections(full_languages=True),
                ).to_md()
            )

    @property
    def is_excluded(self) -> bool:
        return self.module.exclude_public

    @property
    def page(self) -> str:
        text = self._generate_frontmatter()
        text += self._generate_module_info()
        text += self._generate_generated_appendix()
        if (human := human_pages / f"{self.name}.md").exists():
            log.debug("- Appending human-maintained page")
            with human.open("r", encoding="utf-8") as f:
                text += "\n---\n" + f.read()

        return text


async def generate_wiki_pages(
    help_modules: Mapping[str, ModuleHelp],
) -> None:
    log.info("Generating wiki documentation...")

    if not wiki_modules.exists():
        wiki_modules.mkdir()

    # Cleanup the modules directory
    for f in wiki_modules.rglob("*"):
        f.unlink()
    wiki_modules.rmdir()

    # Create the modules directory
    wiki_modules.mkdir()

    # Generate wiki pages for each module
    for module_name, module_help in help_modules.items():
        log.debug(f"Generating wiki page for {module_name}")
        page = ModuleWikiPage(module_name, module_help, help_modules)

        if page.is_excluded:
            log.debug(f"Module {module_name} is excluded from the help, skipping")
            continue

        # Generate the module's README.md file
        module_index = wiki_modules / f"{module_name}.md"
        module_index.touch()
        readme_file = module_index.open("w", encoding="utf-8")
        readme_file.write(page.page)

        readme_file.close()

    log.info("Generating wiki documentation done!")
