from __future__ import annotations

import math

from stfu_tg import Code, Doc, Italic, KeyValue, Section, Template

from sophie_bot.config import CONFIG
from sophie_bot.services.migrations import get_migration_status
from sophie_bot.utils.i18n import gettext as _
from sophie_bot.utils.i18n import lazy_gettext as l_
from sophie_bot.versions import SOPHIE_BRANCH, SOPHIE_COMMIT, SOPHIE_VERSION
from src.telegram.filters.cmd import CMDFilter
from src.telegram.filters.user_status import IsOP
from src.telegram.modules import get_module_manifest
from src.telegram.services.application import ApplicationServices
from src.telegram.utils import flags
from src.telegram.utils.handlers import SophieMessageHandler


def convert_size(size_bytes: int) -> str:
    if size_bytes == 0:
        return "0B"
    size_name = ("B", "KB", "MB", "GB", "TB", "PB", "EB", "ZB", "YB")
    i = math.floor(math.log(size_bytes, 1024))
    p = math.pow(1024, i)
    s = round(size_bytes / p, 2)
    return f"{s} {size_name[i]}"


async def get_system_stats(services: ApplicationServices, /) -> Doc:
    doc = Doc()

    doc += Section(
        Italic(CONFIG.environment),
        (Template(_("Debug mode: {mode}"), mode=CONFIG.debug_mode) if CONFIG.debug_mode != "off" else None),
        KeyValue(_("Version"), Italic(SOPHIE_VERSION)),
        KeyValue(_("Commit"), Code(SOPHIE_COMMIT)),
        KeyValue(_("Branch"), Italic(SOPHIE_BRANCH)),
        KeyValue(_("Webhooks"), Code(CONFIG.webhooks_port)) if CONFIG.webhooks_enable else _("Long-polling mode"),
        title=_("Environment"),
    )

    technical_section = Section(title=_("Technical info"))

    local_db = await services.db.database.command("dbstats")
    if "fsTotalSize" in local_db:
        technical_section += KeyValue(
            _("Database size"),
            Template(
                _("{db_size}, free {db_free}"),
                db_size=Code(convert_size(local_db["dataSize"])),
                db_free=Code(convert_size(local_db["fsTotalSize"] - local_db["fsUsedSize"])),
            ),
        )
    else:
        technical_section += KeyValue(
            _("Database size"),
            Template(
                _("{db_size}, free {db_free}"),
                db_size=Code(convert_size(local_db["storageSize"])),
                db_free=Code(convert_size(536870912 - local_db["storageSize"])),
            ),
        )

    technical_section += KeyValue(_("Redis keys"), Code(await services.redis.dbsize()))

    technical_section += KeyValue(
        _("Modules"),
        Template(_("{modules} loaded"), modules=Code(len(services.modules.modules))),
    )

    # Migrations
    migration_status = await get_migration_status()
    if migration_status["status"] == "ok":
        technical_section += KeyValue(
            _("Migrations"),
            Template(
                _("{total} total, {applied} applied, {pending} pending"),
                total=Code(migration_status["total"]),
                applied=Code(migration_status["applied"]),
                pending=Code(migration_status["pending"]),
            ),
        )

    doc += technical_section
    return doc


@flags.handler_help(description=l_("Show bot statistics."))
class StatsHandler(SophieMessageHandler):
    @staticmethod
    def filters():
        return CMDFilter(("stats",)), IsOP(True)

    async def handle(self):
        sec = Doc()

        for module in self.services.modules.modules.values():
            stats = get_module_manifest(module).stats
            if stats:
                sec += await stats(self.services)

        await self.event.reply(str(sec))
