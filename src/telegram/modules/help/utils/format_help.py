from collections.abc import Sequence

from ass_tg.types.base_abc import ArgFabric
from stfu_tg import Code, HList, Italic, Section, Template, VList
from stfu_tg.doc import Element

from sophie_bot.utils.i18n import LazyProxy
from sophie_bot.utils.i18n import gettext as _
from sophie_bot.utils.i18n import lazy_gettext as l_
from src.telegram.modules.help.utils.extract_info import HandlerHelp


def format_cmd(cmd: str) -> Element:
    return Code(f"/{cmd}")


def format_cmd_args(arguments: dict[str, ArgFabric], as_code: bool = False) -> HList:
    # An argument with no description has nothing to show: rendering it anyway printed "<None>".
    described = [arg for arg in arguments.values() if arg.description]
    formatted_descriptions = (Code(f"<{arg.description}>") if as_code else f"<{arg.description}>" for arg in described)
    return HList(*formatted_descriptions)


def format_handler(handler: HandlerHelp, show_only_in_groups: bool = True, show_disable_able: bool = True):
    cmd_and_args = HList(
        HList(*(format_cmd(cmd) for cmd in handler.cmds)),
        format_cmd_args(handler.args) if handler.args else None,
        Italic(_("— Only in groups")) if show_only_in_groups and handler.only_chats else None,
        Italic(Template(_("({value})"), value=_("Disable-able")))
        if show_disable_able and handler.disableable
        else None,
    )
    if not handler.description:
        return cmd_and_args

    # TODO: Fix indents in ASS
    return Section(
        Italic(handler.description),
        title=cmd_and_args,
        title_bold=False,
        title_underline=False,
        title_postfix="",
        indent=3,
    )


def format_handlers(all_cmds: Sequence[HandlerHelp], **kwargs):
    return VList(*(format_handler(handler, **kwargs) for handler in all_cmds))


def format_handler_item(handler: HandlerHelp) -> Element:
    """One command as a single line, for use inside a list.

    ``format_handler`` wraps the description in a Section, whose title becomes a heading in rich
    rendering — a heading per command inside a list reads as a broken outline.
    """
    cmd_and_args = HList(
        HList(*(format_cmd(cmd) for cmd in handler.cmds)),
        format_cmd_args(handler.args) if handler.args else None,
        Italic(_("(PM-only)")) if handler.group is not None and handler.only_pm else None,
        Italic(_("(Only admins)")) if handler.group is not None and handler.only_admin else None,
    )
    if not handler.description:
        return cmd_and_args

    return Template("{cmd_and_args}: {description}", cmd_and_args=cmd_and_args, description=handler.description)


def group_handlers(handlers: Sequence[HandlerHelp]) -> list[tuple[str | LazyProxy, list[HandlerHelp]]]:
    cmds = []
    pm_cmds = []
    admin_only_cmds = []
    named_groups: dict[str, list[HandlerHelp]] = {}

    for handler in handlers:
        # Skip OP-only handlers
        if handler.only_op:
            continue

        if handler.group is not None:
            named_groups.setdefault(str(handler.group), []).append(handler)
        elif handler.only_pm:
            pm_cmds.append(handler)
        elif handler.only_admin:
            admin_only_cmds.append(handler)
        else:
            cmds.append(handler)

    groups: list[tuple[str | LazyProxy, list[HandlerHelp]]] = []

    if cmds:
        groups.append((l_("Commands"), cmds))
    groups.extend(named_groups.items())
    if pm_cmds:
        groups.append((l_("PM-only"), pm_cmds))
    if admin_only_cmds:
        groups.append((l_("Only admins"), admin_only_cmds))

    return groups
