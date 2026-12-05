import tracemalloc

from sophie_bot.config import CONFIG
from sophie_bot.modes import SOPHIE_MODE, SophieModes
from sophie_bot.services.sentry import init_sentry
from sophie_bot.utils.logger import log

if CONFIG.sentry_url:
    init_sentry()

if CONFIG.memory_debug:
    log.warning("Enabling memory debug!")
    tracemalloc.start()

if SOPHIE_MODE == SophieModes.bot:
    from src.telegram.mode import start_bot_mode

    log.info("Starting the bot mode...")
    start_bot_mode()

elif SOPHIE_MODE == SophieModes.discord:
    from src.discord.mode import start_discord_mode

    log.info("Starting the Discord mode...")
    start_discord_mode()

elif SOPHIE_MODE == SophieModes.scheduler:
    from sophie_bot.modes.scheduler import start_scheduler_mode

    log.info("Starting the scheduler mode...")
    start_scheduler_mode()

elif SOPHIE_MODE == SophieModes.rest:
    from sophie_bot.modes.rest import start_rest_mode

    log.info("Starting the REST mode...")
    start_rest_mode()
